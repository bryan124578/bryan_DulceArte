from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('pasteleria', '0005_roles_operativos')]
    operations = [
        migrations.AddField(
            model_name='pedido',
            name='consumo_insumos',
            field=models.JSONField(blank=True, editable=False, null=True),
        ),
    ]
