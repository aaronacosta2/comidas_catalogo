import os
import json
import mercadopago
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from django.conf import settings
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from productos.models import Producto, VarianteProducto
from .models import Carrito, DetalleVenta
from ventas.models import Venta
from productos.models import Producto

# ── Constantes ─────────────────────────────────────────────────────────────────

COMISIONES = {
    'debito':    0.008,   # 0.8%
    '1':         0.0299,  # 2.99%
    '3':         0.0599,  # 5.99%
    '6':         0.0999,  # 9.99%
    '12':        0.1699,  # 16.99%
}

COSTOS_ENVIO = {
    'villa carlos paz': 2000,
    'mayu sumaj':       1000,
    'san antonio':      1500,
    'cuesta blanca':    1800,
    'icho cruz':        2000,
}

# ── Helpers ────────────────────────────────────────────────────────────────────
     
def calcular_envio(direccion, metodo_entrega):
    # En esta web de comidas el envío no se cobra desde Mercado Pago.
    # El cliente coordina el envío por WhatsApp después de hacer el pedido.
    return 0

def agregar_carrito(request, producto_id):
    producto = get_object_or_404(Producto, id=producto_id)

    variante_id = request.POST.get('variante_id') or request.GET.get('variante_id')
    cantidad_elegida = int(request.POST.get('cantidad') or request.GET.get('cantidad') or 1)
    variante_nombre = ''
    precio_extra = 0

    if variante_id:
        variante_obj = get_object_or_404(VarianteProducto, id=variante_id, producto=producto)

        variante_nombre = ' - '.join([
            f'{opcion.grupo.nombre}: {opcion.nombre}'
            for opcion in variante_obj.opciones.all()
        ])

        precio_extra = variante_obj.precio_extra
    else:
        variante_id = ''
        variante_nombre = ''

    session_key = request.session.session_key
    if not session_key:
        request.session.create()
        session_key = request.session.session_key

    variante_guardada = variante_nombre if variante_nombre else ''

    item, created = Carrito.objects.get_or_create(
        producto=producto,
        session_key=session_key,
        variante=variante_guardada,
        precio_extra=precio_extra,
        defaults={'cantidad': cantidad_elegida}
    )

    if not created:
        item.cantidad += cantidad_elegida
        item.save()

    return redirect('ver_carrito')

def ver_carrito(request):
    session_key = request.session.session_key
    items = Carrito.objects.filter(session_key=session_key)

    total_productos = sum(item.subtotal for item in items)
    direccion = request.GET.get('direccion', '')
    metodo_entrega = request.GET.get('metodo_entrega', 'local')
    envio = calcular_envio(direccion, metodo_entrega)
    total = total_productos + envio

    return render(request, 'carrito/ver_carrito.html', {
        'items': items,
        'total': total,
        'total_productos': total_productos,
        'envio': envio,
        'direccion': direccion,
        'metodo_entrega': metodo_entrega,
    })


def elegir_cuotas(request):
    session_key = request.session.session_key
    items = Carrito.objects.filter(session_key=session_key)

    metodo_entrega = request.GET.get('metodo_entrega', 'local')
    direccion = request.GET.get('direccion', '')

    # El envío se coordina por WhatsApp, por eso calcular_envio siempre devuelve 0.
    total_base = float(sum(item.subtotal for item in items)) + calcular_envio(direccion, metodo_entrega)

    opciones = [
        {
            'valor': 'debito',
            'label': 'Débito',
            'comision_pct': '0.8%',
            'total': round(total_base * (1 + COMISIONES.get('debito', 0.008)), 2),
        },
        {
            'valor': '1',
            'label': 'Crédito 1 cuota',
            'comision_pct': '2.99%',
            'total': round(total_base * (1 + COMISIONES.get('1', 0.0299)), 2),
        },
        {
            'valor': '3',
            'label': 'Crédito 3 cuotas',
            'comision_pct': '5.99%',
            'total': round(total_base * (1 + COMISIONES.get('3', 0.0599)), 2),
            'cuota': round(total_base * (1 + COMISIONES.get('3', 0.0599)) / 3, 2),
        },
        {
            'valor': '6',
            'label': 'Crédito 6 cuotas',
            'comision_pct': '9.99%',
            'total': round(total_base * (1 + COMISIONES.get('6', 0.0999)), 2),
            'cuota': round(total_base * (1 + COMISIONES.get('6', 0.0999)) / 6, 2),
        },
        {
            'valor': '12',
            'label': 'Crédito 12 cuotas',
            'comision_pct': '16.99%',
            'total': round(total_base * (1 + COMISIONES.get('12', 0.1699)), 2),
            'cuota': round(total_base * (1 + COMISIONES.get('12', 0.1699)) / 12, 2),
        },
    ]

    return render(request, 'carrito/elegir_cuotas.html', {
        'opciones': opciones,
        'total_base': total_base,
        'metodo_entrega': metodo_entrega,
        'direccion': direccion,
    })


def pagar(request):
    sdk = mercadopago.SDK(os.environ.get("MERCADOPAGO_ACCESS_TOKEN"))

    session_key = request.session.session_key
    items_carrito = Carrito.objects.filter(session_key=session_key).select_related('producto')

    if not items_carrito.exists():
        return HttpResponse("Error: el carrito está vacío")

    metodo_entrega = request.GET.get('metodo_entrega', 'local')
    direccion = request.GET.get('direccion', '').strip()
    metodo_pago = request.GET.get('metodo_pago', 'debito')
    cuotas = request.GET.get('cuotas', '1')

    if metodo_pago not in ('debito', 'credito'):
        metodo_pago = 'debito'

    if cuotas not in ('1', '3', '6', '12'):
        cuotas = '1'

    clave_comision = 'debito' if metodo_pago == 'debito' else cuotas
    comision = COMISIONES.get(clave_comision, COMISIONES.get('debito', 0.008))

    total = 0
    items_mp = []
    items_detalle = []

    for item in items_carrito:
        precio_con_comision = round(float(item.producto.precio) * (1 + comision), 2)
        subtotal_item = round(precio_con_comision * item.cantidad, 2)
        total += subtotal_item

        items_mp.append({
            "title": item.producto.nombre,
            "quantity": int(item.cantidad),
            "currency_id": "ARS",
            "unit_price": precio_con_comision,
        })

        items_detalle.append({
            "producto": item.producto,
            "cantidad": item.cantidad,
            "subtotal": subtotal_item,
        })

    venta = Venta.objects.create(
        total=round(total, 2),
        metodo_entrega=metodo_entrega,
        direccion=direccion,
        metodo_pago=metodo_pago,
        session_key=session_key,
        pagado=False,
    )

    for i in items_detalle:
        DetalleVenta.objects.create(
            venta=venta,
            producto=i["producto"],
            cantidad=i["cantidad"],
            subtotal=i["subtotal"],
        )

    installments = int(cuotas)

   # Definir excluded ANTES de preference_data
    if metodo_pago == 'debito':
        excluded_types = [{"id": "credit_card"}]
        max_cuotas = 1
    else:
        excluded_types = [{"id": "debit_card"}]
        max_cuotas = int(cuotas)

    preference_data = {
        "items": items_mp,
        "payment_methods": {
            "excluded_payment_types": excluded_types,  # ← acá adentro
            "installments": max_cuotas,
        },
        "back_urls": {
            "success": "https://comidas-web-oqgp.onrender.com/carrito/pago-exitoso/",
            "failure": "https://comidas-web-oqgp.onrender.com/carrito/",
            "pending": "https://comidas-web-oqgp.onrender.com/carrito/",
        },
        "auto_return": "approved",  # ← también te faltaba esto
        "external_reference": str(venta.id),
    }
    
    try:
        preference_response = sdk.preference().create(preference_data)

        print("=== RESPUESTA MP ===")
        print(json.dumps(preference_response, indent=4))

        preference = preference_response.get("response", {})
        init = preference.get("sandbox_init_point") or preference.get("init_point")

        if init:
            return redirect(init)

        venta.delete()
        return HttpResponse(f"Error al generar pago: {preference_response}")

    except Exception as e:
        venta.delete()
        return HttpResponse(f"Error: {repr(e)}")
@csrf_exempt
def webhook(request):
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return HttpResponse("Bad request", status=400)

    if data.get("type") != "payment":
        return HttpResponse("OK")

    payment_id = data.get("data", {}).get("id")
    if not payment_id:
        return HttpResponse("OK")

    sdk = mercadopago.SDK(os.environ.get("MERCADOPAGO_ACCESS_TOKEN"))
    payment = sdk.payment().get(payment_id).get("response", {})

    if payment.get("status") != "approved":
        return HttpResponse("OK")

    external_ref = payment.get("external_reference")
    if not external_ref:
        return HttpResponse("OK")

    try:
        venta = Venta.objects.get(id=external_ref, pagado=False)
    except Venta.DoesNotExist:
        return HttpResponse("OK")

    # Descontar stock
    for detalle in venta.detalleventa_set.select_related('producto').all():
        detalle.producto.stock -= detalle.cantidad
        detalle.producto.save()

    # Limpiar carrito y confirmar venta
    Carrito.objects.filter(session_key=venta.session_key).delete()
    venta.pagado = True
    venta.save()

    # Notificación por WhatsApp
    _enviar_whatsapp(venta)

    return HttpResponse("OK")


def _enviar_whatsapp(venta):
    """Arma el mensaje de WhatsApp y hace redirect — se llama desde el webhook."""
    detalles = venta.detalleventa_set.select_related('producto').all()

    mensaje  = "🐾 *FORRAJERÍA EL LUCERO*%0A"
    mensaje += "━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += "✅ *NUEVO PEDIDO RECIBIDO*%0A"
    mensaje += "━━━━━━━━━━━━━━━━━━━━%0A%0A"
    mensaje += "🛒 *Productos:*%0A"

    for detalle in detalles:
        mensaje += f"▪ {detalle.producto.nombre}%0A"
        mensaje += f"  Cantidad: {detalle.cantidad} x ${detalle.producto.precio} = ${detalle.subtotal}%0A"

    mensaje += "%0A━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += f"💰 *Total:* ${venta.total}%0A"
    mensaje += f"💳 *Pago:* Mercado Pago ({venta.metodo_pago})%0A"
    mensaje += f"🚚 *Entrega:* {venta.metodo_entrega}%0A"

    if venta.metodo_entrega == 'envio':
        mensaje += f"📍 *Dirección:* {venta.direccion}%0A"

    mensaje += "%0A━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += f"🔢 *Nº de venta:* {venta.id}%0A"
    mensaje += f"📅 *Fecha:* {venta.fecha.strftime('%d/%m/%Y %H:%M')}"

    # ⚠️ El webhook no puede hacer redirect, solo loguea la URL
    # El redirect a WhatsApp tiene que hacerlo pago_exitoso (vista del cliente)
    print(f"WA_URL: https://wa.me/5493541620247?text={mensaje}")


def pago_exitoso(request):
    """
    MP redirige al cliente acá después del pago.
    El stock ya fue descontado en el webhook — acá solo mostramos confirmación
    y mandamos el WhatsApp al dueño.
    """
    metodo_entrega = request.GET.get('metodo_entrega', 'No especificado')
    direccion      = request.GET.get('direccion', 'No especificada')

    # Buscar la última venta pagada de esta sesión
    session_key = request.session.session_key
    venta = Venta.objects.filter(session_key=session_key, pagado=True).order_by('-fecha').first()

    if not venta:
        # El webhook todavía no llegó (puede pasar con delay) — mostramos confirmación igual
        return render(request, 'carrito/compra_exitosa.html', {
            'metodo_entrega': metodo_entrega,
            'direccion': direccion,
        })

    # Redirigir a WhatsApp con el resumen
    detalles = venta.detalleventa_set.select_related('producto').all()

    mensaje  = "🐾 *FORRAJERÍA EL LUCERO*%0A"
    mensaje += "━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += "✅ *NUEVO PEDIDO RECIBIDO*%0A"
    mensaje += "━━━━━━━━━━━━━━━━━━━━%0A%0A"
    mensaje += "🛒 *Productos:*%0A"

    for detalle in detalles:
        mensaje += f"▪ {detalle.producto.nombre}%0A"
        mensaje += f"  Cantidad: {detalle.cantidad} x ${detalle.producto.precio} = ${detalle.subtotal}%0A"

    mensaje += "%0A━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += f"💰 *Total:* ${venta.total}%0A"
    mensaje += f"💳 *Pago:* Mercado Pago ({venta.metodo_pago})%0A"
    mensaje += f"🚚 *Entrega:* {venta.metodo_entrega}%0A"

    if venta.metodo_entrega == 'envio':
        mensaje += f"📍 *Dirección:* {venta.direccion}%0A"

    mensaje += "%0A━━━━━━━━━━━━━━━━━━━━%0A"
    mensaje += f"🔢 *Nº de venta:* {venta.id}%0A"
    mensaje += f"📅 *Fecha:* {venta.fecha.strftime('%d/%m/%Y %H:%M')}"

    return redirect(f"https://wa.me/5493541620247?text={mensaje}")


def pago_error(request):
    return render(request, 'pago_error.html')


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


def vaciar_carrito(request):
    session_key = request.session.session_key
    Carrito.objects.filter(session_key=session_key).delete()
    return redirect('/carrito/')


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

    pdf.line(50, y, 500, y); y -= 20
    pdf.drawString(50, y, "Producto")
    pdf.drawString(300, y, "Cant.")
    pdf.drawString(400, y, "Subtotal")
    y -= 20
    pdf.line(50, y, 500, y); y -= 20

    for detalle in venta.detalleventa_set.all():
        pdf.drawString(50, y, detalle.producto.nombre)
        pdf.drawString(300, y, str(detalle.cantidad))
        pdf.drawString(400, y, f"${detalle.subtotal}")
        y -= 25

    pdf.line(50, y, 500, y); y -= 30
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(350, y, f"TOTAL: ${venta.total}")
    pdf.save()

    return response


def comprobante(request, venta_id):
    venta = Venta.objects.get(id=venta_id)
    detalles = venta.detalleventa_set.all()
    return render(request, 'comprobante.html', {'venta': venta, 'detalles': detalles})


def comprar(request):
    session_key = request.session.session_key
    items = Carrito.objects.filter(session_key=session_key)

    for item in items:
        if item.producto.stock < item.cantidad:
            return render(request, 'carrito/error_stock.html', {'producto': item.producto})

    total = sum(item.subtotal for item in items)
    venta = Venta.objects.create(total=total)

    for item in items:
        item.producto.stock -= item.cantidad
        item.producto.save()

    items.delete()
    return render(request, 'carrito/compra_exitosa.html', {'venta': venta}) 