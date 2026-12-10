'use strict';

const catalog = JSON.parse(document.getElementById('catalog-data').textContent);
const cart = new Map();
const $ = id => document.getElementById(id);
const money = n => new Intl.NumberFormat('es-CL', {
    style: 'currency', currency: 'CLP'
}).format(n);

function node(tag, text, cls) {
    const el = document.createElement(tag);
    el.textContent = text;
    if (cls) el.className = cls;
    return el;
}

function add(product) {
    cart.set(product.id, Math.min((cart.get(product.id) || 0) + 1, product.stock));
    renderCart();
}

function products() {
    const q = $('search').value.trim().toLowerCase();
    $('products').replaceChildren();
    const list = catalog.filter(p => p.nombre.toLowerCase().includes(q) || p.codigo.toLowerCase().includes(q));
    for (const p of list.slice(0, 60)) {
        const button = node('button', '', 'product-tile');
        button.type = 'button';
        button.append(node('small', p.codigo), node('strong', p.nombre), node('span', money(p.precio) + ' · Stock ' + p.stock));
        button.addEventListener('click', () => add(p));
        $('products').append(button);
    }
    if (!list.length) $('products').append(node('p', 'Sin productos disponibles.'));
}

function renderCart() {
    let total = 0;
    $('cart').replaceChildren();
    for (const [id, qty] of cart) {
        const p = catalog.find(x => x.id === id);
        total += p.precio * qty;
        const row = node('div', '', 'cart-row');
        row.append(node('span', p.nombre));
        const controls = node('div', '', 'qty');
        for (const delta of [-1, 1]) {
            if (delta === 1) controls.append(node('span', qty));
            const button = node('button', delta === 1 ? '+' : '−', 'btn btn-outline-secondary btn-sm');
            button.type = 'button';
            button.disabled = delta === 1 && qty >= p.stock;
            button.onclick = () => {
                const n = qty + delta;
                if (n <= 0) cart.delete(id);
                else cart.set(id, n);
                renderCart();
            };
            controls.append(button);
        }
        row.append(controls, node('strong', money(p.precio * qty)));
        $('cart').append(row);
    }
    if (!cart.size) $('cart').append(node('p', 'Carrito vacío.', 'muted'));
    $('total').textContent = money(total);
    // solo se envían los ids y las cantidades; el servidor calcula el total
    $('carrito').value = JSON.stringify(Object.fromEntries(cart));
    $('confirm').disabled = !cart.size;
    $('pending').disabled = !cart.size;
}

$('search').addEventListener('input', products);
$('search').addEventListener('keydown', e => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    const p = catalog.find(p => p.codigo === $('search').value.trim());
    if (p) {
        add(p);
        $('search').value = '';
        products();
    }
});
$('sale-form').addEventListener('submit', e => {
    if (!cart.size || !window.confirm('¿Registrar esta venta?')) e.preventDefault();
});
products();
renderCart();
