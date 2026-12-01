from django.db import migrations


def crear_roles(apps, schema_editor):
    grupo = apps.get_model('auth', 'Group')
    for nombre in ('Administrador', 'Cocina', 'Repartidor'):
        grupo.objects.using(schema_editor.connection.alias).get_or_create(name=nombre)


class Migration(migrations.Migration):
    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('pasteleria', '0004_pedido_direccion_entrega'),
    ]
    operations = [migrations.RunPython(crear_roles, migrations.RunPython.noop)]
