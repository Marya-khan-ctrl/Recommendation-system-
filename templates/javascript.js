// Sample product data (in real app, this would come from the backend)
let cart = [];
let productsData = [];

// DOM Elements
const productsContainer = document.getElementById('products-container');
const cartModal = document.getElementById('cart-modal');
const cartItemsEl = document.getElementById('cart-items');
const cartTotalEl = document.getElementById('cart-total');
const cartCountEl = document.querySelector('.cart-count');

// Initialize the app
document.addEventListener('DOMContentLoaded', () => {
    fetchProducts();
    setupEventListeners();
});

function fetchProducts() {
    // In a real app, this would be a fetch call to your backend
    fetch('/')
        .then(response => response.json())
        .then(data => {
            productsData = data.products;
            renderProducts(productsData);
        })
        .catch(error => console.error('Error:', error));
}

function renderProducts(products) {
    productsContainer.innerHTML = '';
    
    products.forEach(product => {
        const productEl = document.createElement('div');
        productEl.className = 'product-card';
        productEl.innerHTML = `
            <div class="product-image">
                <img src="/static/images/${product.image}" alt="${product.name}">
            </div>
            <div class="product-info">
                <h3 class="product-title">${product.name}</h3>
                <p class="product-description">${product.description.substring(0, 60)}...</p>
                <p class="product-price">$${product.price.toFixed(2)}</p>
                <button class="add-to-cart" onclick="addToCart(${product.id})">Add to Cart</button>
                <button class="view-similar" onclick="findSimilarProducts(${product.id})">Find Similar</button>
            </div>
        `;
        productsContainer.appendChild(productEl);
    });
}

function setupEventListeners() {
    // Price sort
    document.getElementById('price-sort').addEventListener('change', (e) => {
        const value = e.target.value;
        let sortedProducts = [...productsData];
        
        if (value === 'low-high') {
            sortedProducts.sort((a, b) => a.price - b.price);
        } else if (value === 'high-low') {
            sortedProducts.sort((a, b) => b.price - a.price);
        }
        
        renderProducts(sortedProducts);
    });
    
    // Cart icon click
    document.querySelector('.cart').addEventListener('click', openCart);
}

function addToCart(productId) {
    const product = productsData.find(p => p.id === productId);
    const existingItem = cart.find(item => item.id === productId);
    
    if (existingItem) {
        existingItem.quantity += 1;
    } else {
        cart.push({
            ...product,
            quantity: 1
        });
    }
    
    updateCart();
}

function updateCart() {
    cartCountEl.textContent = cart.reduce((total, item) => total + item.quantity, 0);
    
    // Update cart modal
    cartItemsEl.innerHTML = '';
    let total = 0;
    
    cart.forEach(item => {
        const cartItemEl = document.createElement('div');
        cartItemEl.className = 'cart-item';
        cartItemEl.innerHTML = `
            <div class="cart-item-info">
                <img src="/static/images/${item.image}" alt="${item.name}">
                <div>
                    <h4>${item.name}</h4>
                    <p>$${item.price.toFixed(2)} x ${item.quantity}</p>
                </div>
            </div>
            <button onclick="removeFromCart(${item.id})"><i class="fas fa-trash"></i></button>
        `;
        cartItemsEl.appendChild(cartItemEl);
        total += item.price * item.quantity;
    });
    
    cartTotalEl.textContent = `$${total.toFixed(2)}`;
}

function removeFromCart(productId) {
    cart = cart.filter(item => item.id !== productId);
    updateCart();
}

function openCart() {
    cartModal.style.display = 'flex';
}

function closeCart() {
    cartModal.style.display = 'none';
}

// AI Features
function getRecommendations() {
    const userId = 1; // In a real app, this would be the logged-in user's ID
    
    fetch('/recommend', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: `user_id=${userId}`
    })
    .then(response => response.json())
    .then(recommendations => {
        renderProducts(recommendations);
    })
    .catch(error => console.error('Error:', error));
}

function findSimilarProducts(productId) {
    fetch('/similar_images', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: `product_id=${productId}`
    })
    .then(response => response.json())
    .then(similarProducts => {
        const similarProductsEl = document.getElementById('similar-products');
        similarProductsEl.innerHTML = '<h4>Similar Products:</h4>';
        
        similarProducts.forEach(product => {
            const productEl = document.createElement('div');
            productEl.className = 'similar-product';
            productEl.innerHTML = `
                <img src="/static/images/${product.image}" alt="${product.name}" width="60">
                <p>${product.name}</p>
                <p>$${product.price.toFixed(2)}</p>
            `;
            similarProductsEl.appendChild(productEl);
        });
    })
    .catch(error => console.error('Error:', error));
}

function analyzeSentiment() {
    const reviewText = document.getElementById('review-text').value;
    
    fetch('/analyze_review', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: `review_text=${encodeURIComponent(reviewText)}`
    })
    .then(response => response.json())
    .then(data => {
        const sentimentResult = document.getElementById('sentiment-result');
        let sentimentText = '';
        
        if (data.sentiment > 0.2) {
            sentimentText = 'Positive 😊';
            sentimentResult.style.color = 'green';
        } else if (data.sentiment < -0.2) {
            sentimentText = 'Negative 😞';
            sentimentResult.style.color = 'red';
        } else {
            sentimentText = 'Neutral 😐';
            sentimentResult.style.color = 'gray';
        }
        
        sentimentResult.textContent = `Sentiment: ${sentimentText} (Score: ${data.sentiment.toFixed(2)})`;
    })
    .catch(error => console.error('Error:', error));
}

