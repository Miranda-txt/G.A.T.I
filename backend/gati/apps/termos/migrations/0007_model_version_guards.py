"""Protect V2 governance and keep unhomologated issuance fail-closed."""

from django.db import migrations

SQL = r"""
CREATE FUNCTION public.gati_model_version_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE model_class text;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Historico de modelo protegido' USING ERRCODE = '23514';
    END IF;
    SELECT classificacao INTO model_class FROM public.termos_modelotermo
        WHERE id = NEW.modelo_id FOR UPDATE;
    IF model_class IS NULL THEN
        RAISE EXCEPTION 'Versao exige modelo classificado' USING ERRCODE = '23514';
    END IF;
    IF NEW.conteudo->>'classification' IS DISTINCT FROM model_class THEN
        RAISE EXCEPTION 'Classificacao do conteudo divergente' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'INSERT' THEN
        IF NEW.estado <> 'RASCUNHO' OR NEW.submetido_em IS NOT NULL THEN
            RAISE EXCEPTION 'Estado inicial de versao invalido' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END IF;
    IF (NEW.modelo_id, NEW.numero, NEW.autor_id, NEW.criado_em) IS DISTINCT FROM
       (OLD.modelo_id, OLD.numero, OLD.autor_id, OLD.criado_em) THEN
        RAISE EXCEPTION 'Identidade de versao imutavel' USING ERRCODE = '23514';
    END IF;
    IF OLD.estado = 'SUBSTITUIDO' AND to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
        RAISE EXCEPTION 'Versao historica imutavel' USING ERRCODE = '23514';
    END IF;
    IF OLD.estado = 'PUBLICADO' AND (
        (to_jsonb(NEW) - ARRAY['estado','versao','atualizado_em']) IS DISTINCT FROM
        (to_jsonb(OLD) - ARRAY['estado','versao','atualizado_em'])
    ) THEN
        RAISE EXCEPTION 'Versao publicada imutavel' USING ERRCODE = '23514';
    END IF;
    IF NEW.conteudo IS DISTINCT FROM OLD.conteudo AND
       (OLD.estado <> 'RASCUNHO' OR NEW.estado <> 'RASCUNHO') THEN
        RAISE EXCEPTION 'Edite somente rascunho' USING ERRCODE = '23514';
    END IF;
    IF NEW.estado IS DISTINCT FROM OLD.estado AND NOT (
        (OLD.estado = 'RASCUNHO' AND NEW.estado = 'EM_REVISAO') OR
        (OLD.estado = 'EM_REVISAO' AND NEW.estado IN ('RASCUNHO','APROVADO')) OR
        (OLD.estado = 'APROVADO' AND NEW.estado IN ('RASCUNHO','PUBLICADO')) OR
        (OLD.estado = 'PUBLICADO' AND NEW.estado = 'SUBSTITUIDO')
    ) THEN
        RAISE EXCEPTION 'Transicao de versao invalida' USING ERRCODE = '23514';
    END IF;
    IF NEW.estado = OLD.estado AND
       (NEW.submetido_em, NEW.aprovador_id, NEW.aprovado_em, NEW.publicado_em) IS DISTINCT FROM
       (OLD.submetido_em, OLD.aprovador_id, OLD.aprovado_em, OLD.publicado_em) THEN
        RAISE EXCEPTION 'Metadados de aprovacao imutaveis' USING ERRCODE = '23514';
    END IF;
    IF NEW.estado = 'RASCUNHO' AND NEW.submetido_em IS NOT NULL OR
       NEW.estado <> 'RASCUNHO' AND NEW.submetido_em IS NULL OR
       NEW.aprovado_em < NEW.submetido_em OR NEW.publicado_em < NEW.aprovado_em THEN
        RAISE EXCEPTION 'Datas de governanca invalidas' USING ERRCODE = '23514';
    END IF;
    IF NEW.estado = 'PUBLICADO' AND OLD.estado = 'APROVADO' AND
       (NEW.aprovador_id, NEW.aprovado_em, NEW.submetido_em) IS DISTINCT FROM
       (OLD.aprovador_id, OLD.aprovado_em, OLD.submetido_em) THEN
        RAISE EXCEPTION 'Aprovacao nao pode ser reescrita' USING ERRCODE = '23514';
    END IF;
    IF NEW.estado = 'APROVADO' AND NEW.submetido_em IS DISTINCT FROM OLD.submetido_em THEN
        RAISE EXCEPTION 'Submissao nao pode ser reescrita' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER term_v2_version_guard BEFORE INSERT OR UPDATE OR DELETE
    ON public.termos_modelotermoversao FOR EACH ROW EXECUTE FUNCTION public.gati_model_version_guard();

CREATE FUNCTION public.gati_model_identity_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND NEW.classificacao IS DISTINCT FROM OLD.classificacao AND (
        EXISTS (SELECT 1 FROM public.termos_modelotermoversao WHERE modelo_id = OLD.id) OR
        EXISTS (SELECT 1 FROM public.termos_termo WHERE modelo_id = OLD.id)
    ) THEN
        RAISE EXCEPTION 'Classificacao com historico protegida' USING ERRCODE = '23514';
    END IF;
    IF NEW.padrao AND NOT EXISTS (
        SELECT 1 FROM public.termos_modelotermoversao WHERE modelo_id = NEW.id AND estado = 'PUBLICADO'
    ) THEN
        RAISE EXCEPTION 'Padrao exige versao publicada' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER term_v2_identity_guard BEFORE INSERT OR UPDATE
    ON public.termos_modelotermo FOR EACH ROW EXECUTE FUNCTION public.gati_model_identity_guard();

CREATE FUNCTION public.gati_model_default_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.termos_modelotermo WHERE id = NEW.modelo_id AND padrao)
       AND NOT EXISTS (SELECT 1 FROM public.termos_modelotermoversao
                       WHERE modelo_id = NEW.modelo_id AND estado = 'PUBLICADO') THEN
        RAISE EXCEPTION 'Padrao exige publicacao vigente' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER term_v2_default_guard AFTER INSERT OR UPDATE
    ON public.termos_modelotermoversao DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION public.gati_model_default_guard();

CREATE FUNCTION public.gati_term_v2_binding_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE model_class text; model_active boolean; process_kind text;
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.estado <> 'EM_EDICAO' THEN
        RETURN NEW; -- the existing frozen-term trigger protects issued bytes and links
    END IF;
    SELECT classificacao, ativo INTO model_class, model_active FROM public.termos_modelotermo
        WHERE id = NEW.modelo_id FOR UPDATE;
    IF model_class IS NULL AND NEW.modelo_versao_id IS NULL THEN
        RETURN NEW; -- unchanged legacy contract
    END IF;
    IF NEW.estado NOT IN ('EM_EDICAO','CANCELADO') THEN
        RAISE EXCEPTION 'Emissao V2 depende de T05' USING ERRCODE = '23514';
    END IF;
    IF NEW.estado = 'CANCELADO' THEN
        IF TG_OP = 'UPDATE' AND NEW.modelo_id = OLD.modelo_id AND
           NEW.modelo_versao_id IS NOT DISTINCT FROM OLD.modelo_versao_id THEN
            RETURN NEW;
        END IF;
        RAISE EXCEPTION 'Vinculo documental invalido' USING ERRCODE = '23514';
    END IF;
    SELECT tipo INTO process_kind FROM public.movimentacoes_processomovimentacao WHERE id = NEW.processo_id;
    IF model_class IS NULL OR model_class IS DISTINCT FROM process_kind OR NOT model_active OR NOT EXISTS (
        SELECT 1 FROM public.termos_modelotermoversao WHERE id = NEW.modelo_versao_id
        AND modelo_id = NEW.modelo_id AND estado = 'PUBLICADO'
    ) THEN
        RAISE EXCEPTION 'Selecao de versao publicada invalida' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER term_v2_binding_guard BEFORE INSERT OR UPDATE OF modelo_id, modelo_versao_id, estado, processo_id
    ON public.termos_termo FOR EACH ROW EXECUTE FUNCTION public.gati_term_v2_binding_guard();
"""

REVERSE = """
DROP TRIGGER term_v2_binding_guard ON public.termos_termo;
DROP FUNCTION public.gati_term_v2_binding_guard();
DROP TRIGGER term_v2_default_guard ON public.termos_modelotermoversao;
DROP FUNCTION public.gati_model_default_guard();
DROP TRIGGER term_v2_identity_guard ON public.termos_modelotermo;
DROP FUNCTION public.gati_model_identity_guard();
DROP TRIGGER term_v2_version_guard ON public.termos_modelotermoversao;
DROP FUNCTION public.gati_model_version_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("termos", "0006_model_version_schema")]
    operations = [migrations.RunSQL(SQL, reverse_sql=REVERSE)]
