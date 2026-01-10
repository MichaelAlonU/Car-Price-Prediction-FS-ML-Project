from flask import Flask, request, jsonify
from flask_cors import CORS
import joblib, os
import pandas as pd
from train import train_model

app = Flask(__name__)
CORS(app)

CSV_PATH = 'cars_600.csv'
MODEL_PATH = 'our_prediction.joblib'

if not os.path.exists(MODEL_PATH):
    try:
        train_model()
    except FileNotFoundError as e:
        print(f'[FATAL] {e}')
        exit(1)

data = joblib.load(MODEL_PATH)
model = data['model']
brand_encoder = data['brand_encoder']
model_encoder = data['model_encoder']


@app.route('/brands')
def brands():
    df = pd.read_csv(CSV_PATH)
    return jsonify(sorted(df['brand'].unique().tolist()))


@app.route('/models/<brand>')
def models(brand):
    df = pd.read_csv(CSV_PATH)
    return jsonify(sorted(df[df['brand'] == brand]['model'].unique().tolist()))


@app.route('/years/<brand>/<model_name>')
def years(brand, model_name):
    df = pd.read_csv(CSV_PATH)
    years = sorted(
        df[(df['brand'] == brand) & (df['model'] == model_name)]
        ['year'].unique().tolist()
    )
    return jsonify(years)


@app.route('/engines/<brand>/<model_name>/<int:year>')
def engines(brand, model_name, year):
    df = pd.read_csv(CSV_PATH)
    engines = sorted(
        df[
            (df['brand'] == brand) &
            (df['model'] == model_name) &
            (df['year'] == year)
        ]['engine_size'].unique().tolist()
    )
    return jsonify(engines)


@app.route('/predict', methods=['POST'])
def predict():
    d = request.json

    brand = d['brand']
    model_name = d['model']
    year = int(d['year'])
    engine_size = float(d['engine_size'])

    brand_enc = brand_encoder.transform([brand])[0]
    model_enc = model_encoder.transform([model_name])[0]

    price = model.predict([[brand_enc, model_enc, year, engine_size]])[0]
    return jsonify({'predicted_price': int(price)})


@app.route('/learn', methods=['POST'])
def learn():
    d = request.json
    user_price = float(d['price'])

    if user_price <= 0:
        return jsonify({'error': 'Invalid price'}), 400

    # current prediction..
    brand_enc = brand_encoder.transform([d['brand']])[0]
    model_enc = model_encoder.transform([d['model']])[0]

    predicted = model.predict([[
        brand_enc,
        model_enc,
        int(d['year']),
        float(d['engine_size'])
    ]])[0]

    if int(predicted) == int(user_price):
        return jsonify({'status': 'same price – not saved'})

    df = pd.read_csv(CSV_PATH)
    df = pd.concat([df, pd.DataFrame([{
        'brand': d['brand'],
        'model': d['model'],
        'year': int(d['year']),
        'engine_size': float(d['engine_size']),
        'price': user_price
    }])], ignore_index=True)

    df.to_csv(CSV_PATH, index=False)
    return jsonify({'status': 'saved'})


@app.route('/retrain', methods=['POST'])
def retrain():
    global model, brand_encoder, model_encoder
    try:
        train_model()
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    data = joblib.load(MODEL_PATH)
    model = data['model']
    brand_encoder = data['brand_encoder']
    model_encoder = data['model_encoder']
    return jsonify({'status': 'retrained'})


if __name__ == '__main__':
    host = os.environ.get('FLASK_HOST', '127.0.0.1')
    port = int(os.environ.get('FLASK_PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'true').lower() == 'true'
    app.run(host=host, port=port, debug=debug)

