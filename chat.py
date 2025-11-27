import os
import json
import requests
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

# Load products once at startup
with open("products.json", "r") as f:
    PRODUCTS = json.load(f)

def find_relevant_products(user_msg):
    user_msg_lower = user_msg.lower()
    matches = []
    for p in PRODUCTS:
        if user_msg_lower in p['name'].lower() or user_msg_lower in p['category'].lower():
            matches.append(p)
    return matches

@app.route("/")
def index():
    return render_template("chat.html")

@app.route("/chat", methods=["POST"])
def chat():
    user_message = request.json.get("message")

    matched_products = find_relevant_products(user_message)
    
    product_info = ""
    if matched_products:
        product_info = "\nHere are some products you might be interested in:\n"
        for p in matched_products:
            product_info += f"- {p['name']} ({p['category']}): ₹{p['price']}\n  Description: {p['description']}\n"

    messages = [
        {"role": "system", "content": "You are a helpful assistant specialized in e-commerce products."},
        {"role": "user", "content": user_message + product_info}
    ]

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "HTTP-Referer": "http://localhost:5000",
        "X-Title": "OpenRouter Flask Chatbot"
    }

    data = {
        "model": "openai/gpt-3.5-turbo",
        "messages": messages
    }

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=data
        )
        response.raise_for_status()
        reply = response.json()["choices"][0]["message"]["content"]
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"reply": f"Error: {str(e)}"})

if __name__ == "__main__":
    app.run(debug=True)
