(function () {
    'use strict';

    var buscador = document.getElementById('buscador');
    var cardsProductos = Array.prototype.slice.call(document.querySelectorAll('.producto-card'));
    var cardsCombos = Array.prototype.slice.call(document.querySelectorAll('.combo-card'));
    var sinResultados = document.getElementById('sin-resultados');
    var seccionCombos = document.getElementById('seccion-combos');

    var filtroCategoria = '';
    var filtroSubcategoria = '';

    function normalizar(texto) {
        return (texto || '')
            .toLowerCase()
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '');
    }

    function coincideBusqueda(nombre, texto) {
        if (!texto) {
            return true;
        }
        return normalizar(nombre).indexOf(normalizar(texto)) !== -1;
    }

    function aplicarFiltros() {
        var texto = buscador ? buscador.value.trim() : '';
        var visibles = 0;

        cardsProductos.forEach(function (card) {
            var okCategoria = !filtroCategoria || card.dataset.cat === filtroCategoria;
            var okSubcategoria = !filtroSubcategoria || card.dataset.sub === filtroSubcategoria;
            var okTexto = coincideBusqueda(card.dataset.nombre, texto);
            var mostrar = okCategoria && okSubcategoria && okTexto;

            card.hidden = !mostrar;
            if (mostrar) {
                visibles += 1;
            }
        });

        if (sinResultados) {
            sinResultados.hidden = visibles > 0 || cardsProductos.length === 0;
        }

        if (seccionCombos && cardsCombos.length) {
            var combosVisibles = 0;
            cardsCombos.forEach(function (card) {
                var mostrar = coincideBusqueda(card.dataset.nombre, texto);
                card.hidden = !mostrar;
                if (mostrar) {
                    combosVisibles += 1;
                }
            });
            seccionCombos.hidden = combosVisibles === 0 && texto !== '';
        }
    }

    document.querySelectorAll('.filtro').forEach(function (boton) {
        boton.addEventListener('click', function () {
            document.querySelectorAll('.filtro').forEach(function (otro) {
                otro.classList.remove('activo');
            });
            boton.classList.add('activo');

            filtroCategoria = boton.dataset.cat || '';
            filtroSubcategoria = boton.dataset.sub || '';
            aplicarFiltros();
        });
    });

    if (buscador) {
        buscador.addEventListener('input', aplicarFiltros);
        buscador.addEventListener('search', aplicarFiltros);
    }
})();
