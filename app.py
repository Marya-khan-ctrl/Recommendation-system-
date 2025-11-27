from flask import Flask, render_template, request, redirect, url_for, session, flash
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.cluster import KMeans
import numpy as np
from textblob import TextBlob
import nltk
from chat import chatbot  
from nltk.sentiment import SentimentIntensityAnalyzer
nltk.download('vader_lexicon')

app = Flask(__name__)
app.register_blueprint(chatbot)
app.secret_key = 'your_secret_key'

# Routes
@app.route('/')
def home():
    price_filter = request.args.get('price_filter')
    category_filter = request.args.get('category_filter')
    search_query = request.args.get('search')

    filtered_products = products

    if category_filter:
        filtered_products = [p for p in filtered_products if p['category'].lower() == category_filter.lower()]

    if search_query:
        search_query = search_query.lower()
        filtered_products = [
            p for p in filtered_products 
            if (search_query in p['name'].lower() or 
                search_query in p['category'].lower() or 
                search_query in p['description'].lower())
        ]

    if price_filter is not None:
        try:
            cluster_id = int(price_filter)
            filtered_products = filter_by_price_cluster(filtered_products, cluster_id)
        except:
            pass

    cart_count = len(session.get('cart', []))
    all_categories = sorted(list(set(p['category'] for p in products)))
    
    return render_template('index.html', 
                        products=filtered_products, 
                        price_filter=price_filter, 
                        category_filter=category_filter,
                        search_query=search_query,
                        all_categories=all_categories,
                        cart_count=cart_count)

@app.route('/search_by_category', methods=['POST'])
def search_by_category():
    if 'voice_search' in request.form:
        flash('Voice search detected. Please speak your category now.', 'info')
        return redirect(url_for('home'))
    
    category_name = request.form.get('category_name').strip()
    if not category_name:
        flash('Please enter a category name', 'danger')
        return redirect(url_for('home'))
    
    filtered_products = [
        p for p in products 
        if category_name.lower() == p['category'].lower()
    ]
    
    if not filtered_products:
        flash(f'No products found in category: {category_name}', 'warning')
        return redirect(url_for('home'))
    
    cart_count = len(session.get('cart', []))
    
    return render_template('index.html', 
                        products=filtered_products,
                        category_search=category_name,
                        cart_count=cart_count)

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    product = next((p for p in products if p['id'] == product_id), None)
    if product is None:
        return "Product not found", 404
    recommendations = get_similar_products(product_id, products, tfidf_matrix)
    
    if 'reviews' in product:
        avg_rating = sum(r['rating'] for r in product['reviews']) / len(product['reviews'])
        sentiment_counts = {
            'positive': sum(1 for r in product['reviews'] if r['sentiment'] == 'positive'),
            'neutral': sum(1 for r in product['reviews'] if r['sentiment'] == 'neutral'),
            'negative': sum(1 for r in product['reviews'] if r['sentiment'] == 'negative')
        }
    else:
        avg_rating = 0
        sentiment_counts = {'positive': 0, 'neutral': 0, 'negative': 0}
    
    cart_count = len(session.get('cart', []))
    
    return render_template('product.html', 
                         product=product, 
                         recommendations=recommendations,
                         avg_rating=round(avg_rating, 1),
                         sentiment_counts=sentiment_counts,
                         cart_count=cart_count)

@app.route('/add_review/<int:product_id>', methods=['POST'])
def add_review(product_id):
    product = next((p for p in products if p['id'] == product_id), None)
    if product is None:
        return "Product not found", 404
    
    username = request.form.get('username')
    review_text = request.form.get('review_text')
    rating = int(request.form.get('rating', 0))
    
    if not username or not review_text or not rating:
        flash('Please fill all review fields', 'danger')
        return redirect(url_for('product_detail', product_id=product_id))
    
    sentiment_result = analyze_review_sentiment(review_text)
    emotion = analyze_review_emotion(review_text)
    
    new_review = {
        'user': username,
        'text': review_text,
        'rating': rating,
        'sentiment': sentiment_result['sentiment'],
        'sentiment_scores': sentiment_result['vader_scores'],
        'emotion': emotion
    }
    
    if 'reviews' not in product:
        product['reviews'] = []
    product['reviews'].append(new_review)
    
    flash('Thank you for your review!', 'success')
    return redirect(url_for('product_detail', product_id=product_id))

@app.route('/add_to_cart/<int:product_id>')
def add_to_cart(product_id):
    if 'cart' not in session:
        session['cart'] = []
    
    session['cart'].append(product_id)
    session.modified = True
    
    return redirect(request.referrer or url_for('home'))

@app.route('/cart')
def cart():
    cart_items = []
    cart_counts = {}
    if 'cart' in session:
        for product_id in session['cart']:
            cart_counts[product_id] = cart_counts.get(product_id, 0) + 1
        
        unique_product_ids = set(session['cart'])
        cart_items = []
        for pid in unique_product_ids:
            product = next((p for p in products if p['id'] == pid), None)
            if product:
                product['quantity'] = cart_counts[pid]
                product['total_price'] = product['price'] * product['quantity']
                cart_items.append(product)
    
    total_price = sum(p['total_price'] for p in cart_items)
    cart_count = len(session.get('cart', []))
    
    return render_template('cart.html', 
                         cart_items=cart_items, 
                         total=total_price,
                         cart_count=cart_count)

@app.route('/remove_from_cart/<int:product_id>')
def remove_from_cart(product_id):
    if 'cart' in session and product_id in session['cart']:
        session['cart'].remove(product_id)
        session.modified = True
    return redirect(url_for('cart'))

@app.route('/remove_all_from_cart/<int:product_id>')
def remove_all_from_cart(product_id):
    if 'cart' in session:
        session['cart'] = [pid for pid in session['cart'] if pid != product_id]
        session.modified = True
    return redirect(url_for('cart'))

@app.route('/update_cart/<int:product_id>', methods=['POST'])
def update_cart(product_id):
    if 'cart' in session:
        quantity = int(request.form.get('quantity', 1))
        session['cart'] = [pid for pid in session['cart'] if pid != product_id]
        session['cart'].extend([product_id] * quantity)
        session.modified = True
    
    return redirect(url_for('cart'))

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if request.method == 'POST':
        email = request.form.get('email')
        payment_method = request.form.get('payment_method')
        
        if not email or '@' not in email:
            flash('Please enter a valid email address', 'danger')
            return redirect(url_for('checkout'))
            
        if not payment_method:
            flash('Please select a payment method', 'danger')
            return redirect(url_for('checkout'))
        
        session['checkout_info'] = {
            'email': email,
            'payment_method': payment_method
        }
        
        return redirect(url_for('order_confirmation'))
    
    else:
        cart_items = []
        cart_counts = {}
        if 'cart' in session:
            for product_id in session['cart']:
                cart_counts[product_id] = cart_counts.get(product_id, 0) + 1
            
            unique_product_ids = set(session['cart'])
            cart_items = []
            for pid in unique_product_ids:
                product = next((p for p in products if p['id'] == pid), None)
                if product:
                    product['quantity'] = cart_counts[pid]
                    product['total_price'] = product['price'] * product['quantity']
                    cart_items.append(product)
        
        total_price = sum(p['total_price'] for p in cart_items)
        cart_count = len(session.get('cart', []))
        
        return render_template('checkout.html', 
                            cart_items=cart_items, 
                            total=total_price,
                            cart_count=cart_count)

@app.route('/order_confirmation', methods=['GET', 'POST'])
def order_confirmation():
    if 'checkout_info' not in session:
        return redirect(url_for('checkout'))
    
    if request.method == 'POST':
        order_details = {
            'items': [],
            'total': 0,
            'email': session['checkout_info']['email'],
            'payment_method': session['checkout_info']['payment_method'],
            'order_id': f"ORD-{np.random.randint(100000, 999999)}"
        }
        
        if 'cart' in session:
            cart_counts = {}
            for product_id in session['cart']:
                cart_counts[product_id] = cart_counts.get(product_id, 0) + 1
            
            unique_product_ids = set(session['cart'])
            for pid in unique_product_ids:
                product = next((p for p in products if p['id'] == pid), None)
                if product:
                    order_details['items'].append({
                        'id': product['id'],
                        'name': product['name'],
                        'price': product['price'],
                        'quantity': cart_counts[pid],
                        'total': product['price'] * cart_counts[pid]
                    })
        
        order_details['total'] = sum(item['total'] for item in order_details['items'])
        
        session.pop('cart', None)
        session.pop('checkout_info', None)
        
        return render_template('order_confirmation.html', 
                            order=order_details,
                            cart_count=0)
    
    else:
        cart_items = []
        if 'cart' in session:
            cart_counts = {}
            for product_id in session['cart']:
                cart_counts[product_id] = cart_counts.get(product_id, 0) + 1
            
            unique_product_ids = set(session['cart'])
            for pid in unique_product_ids:
                product = next((p for p in products if p['id'] == pid), None)
                if product:
                    product['quantity'] = cart_counts[pid]
                    product['total_price'] = product['price'] * product['quantity']
                    cart_items.append(product)
        
        total_price = sum(p['total_price'] for p in cart_items)
        cart_count = len(session.get('cart', []))
        
        return render_template('order_confirmation.html',
                            cart_items=cart_items,
                            total=total_price,
                            checkout_info=session['checkout_info'],
                            cart_count=cart_count)


# ... [rest of your code remains the same] ...

# Define products list
products = [
    # Electronics (6 products)
    {"id": 1, "name": "Smartphone X", "category": "Electronics", "price": 29999,
     "description": "High-end smartphone with great camera and performance.",
     "image_url": "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9"},
     
    {"id": 2, "name": "Gaming Laptop", "category": "Electronics", "price": 70000,
     "description": "Powerful laptop designed for gaming and heavy tasks.",
     "image_url": "https://www.hardwarezone.com.sg/thumbs/711483/a.jpg"},
     
    {"id": 3, "name": "Wireless Headphones", "category": "Electronics", "price": 5999,
     "description": "Noise cancelling over-ear wireless headphones.",
     "image_url": "https://boost-lifestyle.co/cdn/shop/files/wave_1.png?v=1738420535"},
     
    {"id": 4, "name": "Smart Watch", "category": "Electronics", "price": 8999,
     "description": "Waterproof smartwatch with heart rate monitor.",
     "image_url": "https://techbase.pk/cdn/shop/files/70889bc053098bc39cdd891d6bf826e0_jpg_750x750_jpg.webp?v=1717153159"},
     
    {"id": 5, "name": "Bluetooth Speaker", "category": "Electronics", "price": 3499,
     "description": "Portable speaker with 20hrs battery life.",
     "image_url": "https://hgtvhome.sndimg.com/content/dam/images/hgtv/fullset/2023/12/6/0/Original_Derek-Trimble_Bluetooth-Speakers-Hero.jpg.rend.hgtvcom.406.305.85.suffix/1701899537145.webp"},
     
    {"id": 6, "name": "4K Camera", "category": "Electronics", "price": 45999,
     "description": "Professional camera for photography.",
     "image_url": "https://c4.wallpaperflare.com/wallpaper/280/433/199/camera-lens-nikon-dslr-wallpaper-preview.jpg"},

    # Fashion & Clothing (6 products)
    {"id": 7, "name": "Leather Jacket", "category": "Fashion", "price": 15000,
     "description": "Stylish leather jacket for casual wear.",
     "image_url": "https://t3.ftcdn.net/jpg/03/56/87/94/360_F_356879404_LGC8ylUxjSJnu35TkDfQ2IXZ3QjFunD5.jpg"},
     
    {"id": 8, "name": "Running Shoes", "category": "Fashion", "price": 4999,
     "description": "Comfortable running shoes with breathable material.",
     "image_url": "https://s3.amazonaws.com/www.irunfar.com/wp-content/uploads/2024/07/25053122/Best-Trail-Running-Shoes-Hoka-Speedgoat-6.jpg"},
     
    {"id": 9, "name": "Jeans", "category": "Fashion", "price": 8999,
     "description": "Traditional denim with basic colors.",
     "image_url": "https://images.pexels.com/photos/603022/pexels-photo-603022.jpeg?cs=srgb&dl=pexels-neosiam-603022.jpg&fm=jpg"},
     
    {"id": 10, "name": "Men's Suit", "category": "Fashion", "price": 12999,
     "description": "Premium formal suit for office wear.",
     "image_url": "https://st2.depositphotos.com/1006463/7311/i/450/depositphotos_73111833-stock-photo-close-up-image-of-three.jpg"},
     
    {"id": 11, "name": "Casual T-Shirt", "category": "Fashion", "price": 999,
     "description": "100% cotton comfortable t-shirt.",
     "image_url": "https://i.etsystatic.com/11887242/r/il/1fd253/4896643141/il_570xN.4896643141_10in.jpg"},
     
    {"id": 12, "name": "Winter Coat", "category": "Fashion", "price": 7999,
     "description": "Warm coat for cold weather.",
     "image_url": "https://saimwear.com/cdn/shop/files/FB-IMG_1699890167497.jpg?v=1699892413&width=533"},

    # Makeup & Beauty (4 products)
    {"id": 13, "name": "Matte Lipstick Set", "category": "Makeup", "price": 1999,
     "description": "Long lasting matte lipstick - 6 shades.",
     "image_url": "https://m.media-amazon.com/images/I/61PRWeXVZGS.AC_UF350,350_QL80.jpg"},
     
    {"id": 14, "name": "Makeup Brush Kit", "category": "Makeup", "price": 1499,
     "description": "Professional 12-piece brush set.",
     "image_url": "https://img.drz.lazcdn.com/static/pk/p/805d55d7e0ebda60daf9ec0d2ad8e4ab.jpg_720x720q80.jpg"},
     
    {"id": 15, "name": "BB Cream", "category": "Makeup", "price": 1299,
     "description": "Lightweight cream with SPF 30.",
     "image_url": "https://www.thepetalsbeauty.com/cdn/shop/files/Bundle_of_2_Flawless_glow_Bb_cream_-_The_Petals_Beauty-4870885.jpg?v=1729596519&width=1445"},
     
    {"id": 16, "name": "Eyeshadow Palette", "category": "Makeup", "price": 2499,
     "description": "12 highly pigmented colors.",
     "image_url": "https://m.media-amazon.com/images/I/81kFGZGkJ8L.AC_UF894,1000_QL80.jpg"},

    # Exercise Equipment (3 products)
    {"id": 17, "name": "Yoga Mat", "category": "Exercise", "price": 1299,
     "description": "Non-slip premium yoga mat.",
     "image_url": "https://cdn.thewirecutter.com/wp-content/media/2024/07/yoga-mat-2048px-1633-2x1-1.jpg?auto=webp&quality=75&crop=1.91:1&width=1200"},
     
    {"id": 18, "name": "Dumbbell Set", "category": "Exercise", "price": 4999,
     "description": "Adjustable weights 5kg-25kg.",
     "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQAU8ODK-JjnVkL5XxprHNQXlDc0CGSylN-CMfdvKXPNKUSfQ6OBCBXEArdv3FxvotjVhQ&usqp=CAU"},
     
    {"id": 19, "name": "Resistance Bands", "category": "Exercise", "price": 899,
     "description": "Set of 5 with different resistance levels.",
     "image_url": "https://www.chalkgear.com/wp-content/uploads/2021/10/resistance-bands.jpg"},

    # Stress Relief (2 products)
    {"id": 20, "name": "Aromatherapy Diffuser", "category": "Stress Relief", "price": 1999,
     "description": "Ultrasonic essential oil diffuser.",
     "image_url": "https://static-01.daraz.pk/p/b8f274cde670aa36418a04027e523f8c.jpg"},
     
    {"id": 21, "name": "Journal Notebook", "category": "Stress Relief", "price": 599,
     "description": "Premium leather journal for writing.",
     "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQPg1TD-CpXDPBc7dj4GJu9N1YXRN5JhEbPxA&s"},

    # Jewelry (3 products)
    {"id": 22, "name": "Diamond Necklace", "category": "Jewelry", "price": 45999,
     "description": "18K gold with real diamonds.",
     "image_url": "https://www.darjewellery.com/product_image/s1200__aHR0cHM6Ly9tZWRpYS5kYXJqZXdlbGxlcnkuaW4vcHJvZHVjdF9pbWFnZXMvczEyMDBfXzE3MjM4OTk5MTMyODcuanBn"},
     
    {"id": 23, "name": "Pearl Earrings", "category": "Jewelry", "price": 9999,
     "description": "Genuine pearl stud earrings.",
     "image_url": "https://elegantjewels.pk/cdn/shop/products/elegant-pearl-crystal-earrings-134843_900x_a50b3a53-4f91-4374-be05-249f59526854.jpg?v=1658774010"},
     
    {"id": 24, "name": "Silver Bracelet", "category": "Jewelry", "price": 4999,
     "description": "925 sterling silver bracelet.",
     "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcR-xJ5rMwqZCCa5HxI6TtzP45hJh6Ex1H-hxA&s"},

    # Household (3 products)
    {"id": 25, "name": "Non-Stick Cookware Set", "category": "Household", "price": 6999,
     "description": "10-piece ceramic coating cookware.",
     "image_url": "https://skcookware.com/cdn/shop/files/17_Pieces_Non-Stick_Galaxy_Gift_Pack_Set_-_Red.png?v=1745489685"},
     
    {"id": 26, "name": "Vacuum Cleaner", "category": "Household", "price": 9999,
     "description": "Bagless with HEPA filter.",
     "image_url": "https://people.com/thmb/EuvJ97Qnftc37lxn7OGQZKdREZ4=/1500x0/filters:no_upscale():max_bytes(150000):strip_icc():focal(999x0:1001x2)/vacuums-people-tested-lead-new-75b5fcf4cc064bbfbb1f8936cfcdf018.jpg"},
     
    {"id": 27, "name": "Air Fryer", "category": "Household", "price": 8999,
     "description": "Digital with 5.5L capacity.",
     "image_url": "https://www.philips.com/c-dam/b2c/master/experience/consistency-campaign/airfryer/EU7/philips-airfryer-uk-thumbnail.jpg"},

    # Furniture (3 products)
    {"id": 28, "name": "Leather Sofa", "category": "Furniture", "price": 45999,
     "description": "3-seater genuine leather sofa.",
     "image_url": "https://media.furniturevillage.co.uk/i/fv/PRODZFRSP000000000054541_shackleton_4-seater-leather-sofa__lifestyle?$medium$&fmt=auto&fmt=auto&w=579"},
     
    {"id": 29, "name": "Study Table", "category": "Furniture", "price": 7999,
     "description": "Ergonomic design with storage.",
     "image_url": "https://i.pinimg.com/736x/76/33/c0/7633c0bec9b06631eae3e4f4418045a3.jpg"},
     
    {"id": 30, "name": "King Size Bed", "category": "Furniture", "price": 35999,
     "description": "With storage and headboard.",
     "image_url": "https://interwood.pk/cdn/shop/files/ALPEN-920X700.jpg?v=1747144167"}
]

# Initialize sentiment analyzer
sia = SentimentIntensityAnalyzer()

# AI Functions
def train_price_clusters(products, n_clusters=3):
    prices = np.array([[p["price"]] for p in products])
    kmeans = KMeans(n_clusters=n_clusters, random_state=42)
    kmeans.fit(prices)
    for i, p in enumerate(products):
        p['price_cluster'] = int(kmeans.labels_[i])
    return products

def build_tfidf_matrix(products):
    corpus = [p['name'] + " " + p['category'] + " " + p['description'] for p in products]
    vectorizer = TfidfVectorizer(stop_words='english')
    tfidf_matrix = vectorizer.fit_transform(corpus)
    return vectorizer, tfidf_matrix

def get_similar_products(product_id, products, tfidf_matrix):
    idx = next(i for i,p in enumerate(products) if p['id'] == product_id)
    cosine_sim = cosine_similarity(tfidf_matrix[idx], tfidf_matrix).flatten()
    similar_indices = cosine_sim.argsort()[::-1][1:4]
    return [products[i] for i in similar_indices]

def filter_by_price_cluster(products, cluster_id):
    return [p for p in products if p.get('price_cluster') == cluster_id]

def get_similar_categories(query_cat, products):
    categories = list(set([p['category'] for p in products]))
    vectorizer = TfidfVectorizer()
    cat_matrix = vectorizer.fit_transform(categories)
    query_vec = vectorizer.transform([query_cat])
    cosine_sim = cosine_similarity(query_vec, cat_matrix).flatten()
    similar_indices = cosine_sim.argsort()[::-1][:3]
    return [categories[i] for i in similar_indices]

def analyze_review_sentiment(text):
    blob = TextBlob(text)
    polarity = blob.sentiment.polarity
    vader_scores = sia.polarity_scores(text)
    
    if vader_scores['compound'] >= 0.05:
        sentiment = "positive"
    elif vader_scores['compound'] <= -0.05:
        sentiment = "negative"
    else:
        sentiment = "neutral"
    
    return {
        "polarity": polarity,
        "vader_scores": vader_scores,
        "sentiment": sentiment
    }

def analyze_review_emotion(text):
    positive_words = ["happy", "great", "amazing", "love", "excellent", "good"]
    negative_words = ["bad", "terrible", "awful", "hate", "disappointing"]
    
    text_lower = text.lower()
    positive_count = sum(1 for word in positive_words if word in text_lower)
    negative_count = sum(1 for word in negative_words if word in text_lower)
    
    if positive_count > negative_count:
        emotion = "happy"
    elif negative_count > positive_count:
        emotion = "angry"
    else:
        emotion = "neutral"
    
    return emotion

def analyze_all_reviews(products):
    for product in products:
        if 'reviews' in product:
            for review in product['reviews']:
                sentiment_result = analyze_review_sentiment(review['text'])
                review['sentiment'] = sentiment_result['sentiment']
                review['sentiment_scores'] = sentiment_result['vader_scores']
                review['emotion'] = analyze_review_emotion(review['text'])
    return products

# Initialize AI models
products = train_price_clusters(products)
vectorizer, tfidf_matrix = build_tfidf_matrix(products)
products = analyze_all_reviews(products)



if __name__ == "__main__":
    app.run(debug=True)