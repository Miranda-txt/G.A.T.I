"""Expand only: no classification or publication of existing templates."""

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("termos", "0005_outbox_task"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.AddField(
            model_name="modelotermo",
            name="classificacao",
            field=models.CharField(blank=True, max_length=12, null=True),
        ),
        migrations.AddField(
            model_name="modelotermo", name="padrao", field=models.BooleanField(default=False)
        ),
        migrations.AddConstraint(
            model_name="modelotermo",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(classificacao__isnull=True)
                    | models.Q(classificacao__in=["ENTREGA", "DEVOLUCAO", "EMPRESTIMO"])
                ),
                name="term_model_class_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="modelotermo",
            constraint=models.CheckConstraint(
                condition=models.Q(padrao=False) | models.Q(ativo=True, classificacao__isnull=False),
                name="term_model_default_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="modelotermo",
            constraint=models.UniqueConstraint(
                fields=["classificacao"], condition=models.Q(padrao=True), name="term_model_default_class"
            ),
        ),
        migrations.CreateModel(
            name="ModeloTermoVersao",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("criado_em", models.DateTimeField(auto_now_add=True)),
                ("atualizado_em", models.DateTimeField(auto_now=True)),
                ("versao", models.PositiveIntegerField(default=1)),
                ("numero", models.PositiveIntegerField()),
                ("estado", models.CharField(default="RASCUNHO", max_length=16)),
                ("conteudo", models.JSONField()),
                (
                    "autor",
                    models.ForeignKey(
                        on_delete=models.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL
                    ),
                ),
                (
                    "aprovador",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                ("submetido_em", models.DateTimeField(blank=True, null=True)),
                ("aprovado_em", models.DateTimeField(blank=True, null=True)),
                ("publicado_em", models.DateTimeField(blank=True, null=True)),
                (
                    "modelo",
                    models.ForeignKey(
                        on_delete=models.PROTECT, related_name="versoes", to="termos.modelotermo"
                    ),
                ),
            ],
            options={
                "ordering": ["modelo_id", "-numero"],
                "constraints": [
                    models.UniqueConstraint(fields=["modelo", "numero"], name="term_model_version_number"),
                    models.UniqueConstraint(
                        fields=["modelo"],
                        condition=models.Q(estado="PUBLICADO"),
                        name="term_model_current_version",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(numero__gte=1), name="term_model_number_positive"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            estado__in=["RASCUNHO", "EM_REVISAO", "APROVADO", "PUBLICADO", "SUBSTITUIDO"]
                        ),
                        name="term_model_version_state",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(
                                estado__in=["RASCUNHO", "EM_REVISAO"],
                                aprovador__isnull=True,
                                aprovado_em__isnull=True,
                            )
                            | models.Q(
                                estado__in=["APROVADO", "PUBLICADO", "SUBSTITUIDO"],
                                aprovador__isnull=False,
                                aprovado_em__isnull=False,
                            )
                        ),
                        name="term_model_approval_valid",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(estado__in=["PUBLICADO", "SUBSTITUIDO"], publicado_em__isnull=False)
                            | models.Q(
                                estado__in=["RASCUNHO", "EM_REVISAO", "APROVADO"], publicado_em__isnull=True
                            )
                        ),
                        name="term_model_publication_valid",
                    ),
                ],
            },
        ),
        migrations.AddField(
            model_name="termo",
            name="modelo_versao",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=models.PROTECT, to="termos.modelotermoversao"
            ),
        ),
    ]
