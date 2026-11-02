
from django import forms
from .models import Pedido
from .models import Despacho
from django.contrib.auth.models import User

class PedidoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = [
            'cliente_nombre',
            'cliente_telefono',
            'direccion_entrega',
            'cantidad',
            'producto',
            'detalles_personalizacion',
            'fecha_hora_entrega',
        ]

        widgets = {
            'fecha_hora_entrega': forms.DateTimeInput(
                attrs={'type': 'datetime-local', 'class': 'form-control'}
            ),
            'detalles_personalizacion': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 3}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for campo in self.fields.values():
            campo.widget.attrs.update({'class': 'form-control'})


class DespachoForm(forms.ModelForm):

    class Meta:
        model = Despacho
        fields = ['pedido', 'repartidor']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Solo mostrar pedidos listos y sin despacho asignado
        self.fields['pedido'].queryset = Pedido.objects.filter(
            estado='LISTO',
            despacho__isnull=True
        )

        # Solo permitir seleccionar usuarios del grupo Repartidor
        self.fields['repartidor'].queryset = User.objects.filter(
            groups__name='Repartidor'
        ).distinct()

        for campo in self.fields.values():
            campo.widget.attrs.update({
                'class': 'form-control'
            })

    def save(self, commit=True):
        despacho = super().save(commit=False)

        # Copiar automáticamente la dirección del pedido
        despacho.direccion_entrega = despacho.pedido.direccion_entrega

        if commit:
            despacho.save()
            self.save_m2m()

        return despacho