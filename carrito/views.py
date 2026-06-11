from PIL.Image import item
from django.shortcuts import render, redirect, get_object_or_404
from .models import Carrito, DetalleVenta
from ventas.models import Venta
from productos.models import Producto
import mercadopago
from django.http import HttpResponse, JsonResponse
from reportlab.pdfgen import canvas
import json
from django.views.decorators.csrf import csrf_exempt
from reportlab.lib.utils import ImageReader
import os
from django.conf import settings



def elegir_cuotas(request):
    """
    Muestra la pantalla de selección de cuotas con el precio final de cada opción.
    """
    session_key = request.session.session_key
    items = Carrito.objects.filter(session_key=session_key)

    metodo_entrega = request.GET.get('metodo_entrega', 'local')
    direccion = request.GET.get('direccion', '')

    total_productos = float(sum(item.subtotal for item in items))

    # Calcular envío
    envio = 0
    if metodo_entrega == 'envio':
        direccion_lower = direccion.lower()
        if 'villa carlos paz' in direccion_lower:
            envio = 2000
        elif 'mayu sumaj' in direccion_lower:
            envio = 1000
        elif 'san antonio' in direccion_lower:
            envio = 1500
        elif 'cuesta blanca' in direccion_lower:
            envio = 1800
        elif 'icho cruz' in direccion_lower:
            envio = 2000

    total_base = float(total_productos) + float(envio)

    # Calcular opciones de cuotas con comisión
    opciones = [    
        {
            'valor': 'debito',
            'label': 'Débito',
            'comision_pct': '0.8%',
            'total': round(total_base * (1 + COMISIONES['debito']), 2),
        },
        {
            'valor': '1',
            'label': 'Crédito 1 cuota',
            'comision_pct': '2.99%',
            'total': round(total_base * (1 + COMISIONES['1']), 2),
        },
        {
            'valor': '3',
            'label': 'Crédito 3 cuotas',
            'comision_pct': '5.99%',
            'total': round(total_base * (1 + COMISIONES['3']), 2),
            'cuota': round(total_base * (1 + COMISIONES['3']) / 3, 2),
        },
        {
            'valor': '6',
            'label': 'Crédito 6 cuotas',
            'comision_pct': '9.99%',
            'total': round(total_base * (1 + COMISIONES['6']), 2),
            'cuota': round(total_base * (1 + COMISIONES['6']) / 6, 2),
        },
        {
            'valor': '12',
            'label': 'Crédito 12 cuotas',
            'comision_pct': '16.99%',
            'total': round(total_base * (1 + COMISIONES['12']), 2),
            'cuota': round(total_base * (1 + COMISIONES['12']) / 12, 2),
        },
    ]

    return render(request, 'carrito/elegir_cuotas.html', {
        'opciones': opciones,
        'total_base': total_base,
        'metodo_entrega': metodo_entrega,
        'direccion': direccion,
    })

COMISIONES = {
    'debito': 0.015,    # ejemplo: 1.5%
    'credito_1': 0.05,  # 1 cuota
    'credito_3': 0.10,
    'credito_6': 0.15,
    # etc...
}

COSTOS_ENVIO = {
    'villa carlos paz': 2000,
    'mayu sumaj': 1000,
    'san antonio': 1500,
    'cuesta blanca': 1800,
    'icho cruz': 2000,
}

def pagar(request):
    sdk = mercadopago.SDK(os.environ.get("MERCADOPAGO_ACCESS_TOKEN"))

    session_key = request.session.session_key
    items_carrito = Carrito.objects.filter(session_key=session_key)

    if not items_carrito.exists():
        return HttpResponse("Error: el carrito está vacío")

    metodo_entrega = request.GET.get('metodo_entrega', 'local')
    direccion = request.GET.get('direccion', '').lower()
    metodo_pago = request.GET.get('metodo_pago', 'debito')  # 'debito' o 'credito'
    cuotas = request.GET.get('cuotas', '1')

    # Construir la clave de comisión
    if metodo_pago == 'debito':
        clave_comision = 'debito'
    else:
        clave_comision = f'credito_{cuotas}'

    comision = COMISIONES.get(clave_comision, COMISIONES['debito'])

    total = 0
    items_mp = []
    items_para_venta = []  # para guardar en la BD después

    for item in items_carrito:
        precio_con_comision = round(float(item.producto.precio) * (1 + comision), 2)
        total += item.cantidad * precio_con_comision

        items_mp.append({
            "title": item.producto.nombre,
            "quantity": int(item.cantidad),
            "currency_id": "ARS",
            "unit_price": precio_con_comision,
        })

        items_para_venta.append({
            "producto": item.producto,
            "cantidad": item.cantidad,
            "precio_unitario": precio_con_comision,
        })

    # Costo de envío
    if metodo_entrega == 'envio':
        for localidad, costo in COSTOS_ENVIO.items():
            if localidad in direccion:
                items_mp.append({
                    "title": "Costo de envío",
                    "quantity": 1,
                    "currency_id": "ARS",
                    "unit_price": float(costo),
                })
                total += costo
                break

    # ✅ Venta pendiente — NO es una venta real todavía
    venta = Venta.objects.create(
        total=round(total, 2),
        metodo_pago=metodo_pago,
        pagado=False,  # se marca True en el webhook
    )
    for i in items_para_venta:
        VentaItem.objects.create(
            venta=venta,
            producto=i["producto"],
            cantidad=i["cantidad"],
            precio_unitario=i["precio_unitario"],
        )

    # ✅ Guardar session_key en la venta para limpiar carrito en webhook
    venta.session_key = session_key  # agregá este campo al modelo también
    venta.save()

    # ✅ Bloquear el método contrario en MP
    if metodo_pago == 'debito':
        excluded = [{"id": "credit_card"}]
    else:
        excluded = [{"id": "debit_card"}]

    preference_data = {
        "items": items_mp,
        "excluded_payment_types": excluded,
        "installments": 1 if metodo_pago == 'debito' else int(cuotas),
        "back_urls": {
            "success": f"https://mi-forrajeria.onrender.com/carrito/pago-exitoso/?metodo_entrega={metodo_entrega}&direccion={direccion}",
            "failure": "https://mi-forrajeria.onrender.com/carrito/",
            "pending": "https://mi-forrajeria.onrender.com/carrito/",
        },
        "auto_return": "approved",
        "external_reference": str(venta.id),
    }

    try:
        preference_response = sdk.preference().create(preference_data)

        if "response" in preference_response:
            preference = preference_response["response"]
            init = preference.get("sandbox_init_point") or preference.get("init_point")
            if init:
                return redirect(init)

        return HttpResponse(f"Error al generar pago: {preference_response}")

    except Exception as e:
        return HttpResponse(f"Error: {repr(e)}")
@csrf_exempt
def webhook(request):
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return HttpResponse("Bad request", status=400)

    if data.get("type") == "payment":
        sdk = mercadopago.SDK(os.environ.get("MERCADOPAGO_ACCESS_TOKEN"))

        payment_id = data.get("data", {}).get("id")
        if not payment_id:
            return HttpResponse("OK")

        payment_info = sdk.payment().get(payment_id)
        payment = payment_info.get("response", {})

        # Solo actuar si el pago fue aprobado
        if payment.get("status") != "approved":
            return HttpResponse("OK")

        external_ref = payment.get("external_reference")
        if not external_ref:
            return HttpResponse("OK")

        try:
            venta = Venta.objects.get(id=external_ref, pagado=False)
        except Venta.DoesNotExist:
            return HttpResponse("OK")  # ya procesado o no existe

        # Descontar stock usando los items guardados
        for venta_item in venta.items.all():
            producto = venta_item.producto
            producto.stock -= venta_item.cantidad
            producto.save()

        # Limpiar carrito
        Carrito.objects.filter(session_key=venta.session_key).delete()

        # Marcar venta como pagada
        venta.pagado = True
        venta.save()

    return HttpResponse("OK")


from django.contrib import messages



def ver_carrito(request):
    session_key = request.session.session_key
    items = Carrito.objects.filter(session_key=session_key)

    total_productos = sum(item.subtotal for item in items)

    direccion = request.GET.get('direccion', '')
    metodo_entrega = request.GET.get('metodo_entrega', 'local')

    envio = 0
    direccion_lower = direccion.lower()

    if metodo_entrega == 'envio':
        if 'villa carlos paz' in direccion_lower:
            envio = 2000
        elif 'mayu sumaj' in direccion_lower:
            envio = 1000
        elif 'san antonio' in direccion_lower:
            envio = 1500
        elif 'cuesta blanca' in direccion_lower:
            envio = 1800
        elif 'icho cruz' in direccion_lower:
            envio = 2000

    total = total_productos + envio

    return render(request, 'carrito/ver_carrito.html', {
        'items': items,
        'total': total,
        'total_productos': total_productos,
        'envio': envio,
        'direccion': direccion,
        'metodo_entrega': metodo_entrega,
    })


def comprar(request):
    session_key = request.session.session_key
    items = Carrito.objects.filter(session_key=session_key)

    for item in items:
        if item.producto.stock < item.cantidad:
            return render(request, 'carrito/error_stock.html', {'producto': item.producto})

    total = sum(item.subtotal for item in items)
    venta = Venta.objects.create(total=total)

    for item in items:
        producto = item.producto
        producto.stock -= item.cantidad
        producto.save()

    items.delete()

    return render(request, 'carrito/compra_exitosa.html', {'venta': venta})


def sumar_cantidad(request, item_id):
    item = get_object_or_404(Carrito, id=item_id)
    item.cantidad += 1
    item.save()

    session_key = request.session.session_key
    total = sum(i.subtotal for i in Carrito.objects.filter(session_key=session_key))

    return JsonResponse({'cantidad': item.cantidad, 'subtotal': item.subtotal, 'total': total})


def restar_cantidad(request, item_id):
    item = get_object_or_404(Carrito, id=item_id)

    if item.cantidad > 1:
        item.cantidad -= 1
        item.save()

    session_key = request.session.session_key
    total = sum(i.subtotal for i in Carrito.objects.filter(session_key=session_key))

    return JsonResponse({'cantidad': item.cantidad, 'subtotal': item.subtotal, 'total': total})


def eliminar_producto(request, item_id):
    item = get_object_or_404(Carrito, id=item_id)
    item.delete()

    session_key = request.session.session_key
    total = sum(i.subtotal for i in Carrito.objects.filter(session_key=session_key))

    return JsonResponse({'total': total})

def pago_exitoso(request):
    session_key = request.session.session_key
    items = Carrito.objects.filter(session_key=session_key)
    total = sum(item.subtotal for item in items)
    metodo_entrega = request.GET.get('metodo_entrega', 'No especificado')
    direccion = request.GET.get('direccion', 'No especificada')

    venta = Venta.objects.create(total=total)

    # Encabezado
    mensaje = "🐾 *FORRAJERÍ    A EL LUCERO*%0A"
    mensaje += "━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += "✅ *NUEVO PEDIDO RECIBIDO*%0A"
    mensaje += "━━━━━━━━━━━━━━━━━━━━%0A%0A"

    # Productos
    mensaje += "🛒 *Productos:*%0A"
    for item in items:
        DetalleVenta.objects.create(
            venta=venta,
            producto=item.producto,
            cantidad=item.cantidad,
            subtotal=item.subtotal,
        )
        item.producto.stock -= item.cantidad
        item.producto.save()
        mensaje += f"▪ {item.producto.nombre}%0A"
        if item.variante:
            mensaje += f" ({item.variante})"
        mensaje += f"%0A  Cantidad: {item.cantidad} x ${item.producto.precio} = ${item.subtotal}%0A"
        mensaje += f"  Cantidad: {item.cantidad} x ${item.producto.precio} = ${item.subtotal}%0A"

    items.delete()

    # Totales y entrega
    mensaje += "%0A━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += f"💰 *Total:* ${total}%0A"
    mensaje += f"💳 *Pago:* Mercado Pago%0A"
    mensaje += f"🚚 *Entrega:* {metodo_entrega}%0A"

    if metodo_entrega == 'envio':
        mensaje += f"📍 *Dirección:* {direccion}%0A"

    mensaje += "%0A━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += f"🔢 *Nº de venta:* {venta.id}%0A"
    mensaje += f"📅 *Fecha:* {venta.fecha.strftime('%d/%m/%Y %H:%M')}"

    return redirect(f"https://wa.me/5493541620247?text={mensaje}")


def pago_error(request):
    return render(request, 'pago_error.html')


def generar_comprobante(request, venta_id):
    venta = Venta.objects.get(id=venta_id)

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="comprobante.pdf"'

    pdf = canvas.Canvas(response)

    logo_path = os.path.join(settings.MEDIA_ROOT, 'logo.png')
    if os.path.exists(logo_path):
        pdf.drawImage(ImageReader(logo_path), 50, 750, width=100, height=50)

    y = 700
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(180, y, "FORRAJERÍA")
    y -= 40

    pdf.setFont("Helvetica", 11)
    pdf.drawString(50, y, f"Venta N°: {venta.id}")
    y -= 20
    pdf.drawString(50, y, f"Fecha: {venta.fecha.strftime('%d/%m/%Y %H:%M')}")
    y -= 30

    pdf.line(50, y, 500, y)
    y -= 20

    pdf.drawString(50, y, "Producto")
    pdf.drawString(300, y, "Cant.")
    pdf.drawString(400, y, "Subtotal")
    y -= 20

    pdf.line(50, y, 500, y)
    y -= 20

    for detalle in venta.detalleventa_set.all():
        pdf.drawString(50, y, detalle.producto.nombre)
        pdf.drawString(300, y, str(detalle.cantidad))
        pdf.drawString(400, y, f"${detalle.subtotal}")
        y -= 25

    pdf.line(50, y, 500, y)
    y -= 30

    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(350, y, f"TOTAL: ${venta.total}")
    pdf.save()

    return response


def vaciar_carrito(request):
    session_key = request.session.session_key
    Carrito.objects.filter(session_key=session_key).delete()
    return redirect('/carrito/')


def comprobante(request, venta_id):
    venta = Venta.objects.get(id=venta_id)
    detalles = venta.detalles.all()
    return render(request, 'comprobante.html', {'venta': venta, 'detalles': detalles})
    
def agregar_carrito(request, producto_id):
    producto = get_object_or_404(Producto, id=producto_id)
    variante = request.GET.get('variante', '')  # ← recibir variante

    session_key = request.session.session_key
    if not session_key:
        request.session.create()
        session_key = request.session.session_key

    item, created = Carrito.objects.get_or_create(
        producto=producto,
        session_key=session_key,
        variante=variante,  # ← distinguir por variante
        defaults={'cantidad': 1}
    )

    if not created:
        item.cantidad += 1
        item.save()

    return redirect('ver_carrito')  