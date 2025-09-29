from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder
import pandas as pd
import joblib
import os

class TransactionCategorizer:
    def __init__(self, model_path="src/ml/transaction_categorizer_model.joblib"):
        self.model_path = model_path
        self.pipeline = Pipeline([
            ('tfidf', TfidfVectorizer(max_features=1000, ngram_range=(1, 2))),
            ('clf', SGDClassifier(loss='log_loss', max_iter=1000, tol=1e-3, random_state=42))
        ])
        self.label_encoder = LabelEncoder()
        self.is_trained = False
        self._load_model()

    def _load_model(self):
        if os.path.exists(self.model_path):
            try:
                self.pipeline, self.label_encoder = joblib.load(self.model_path)
                self.is_trained = True
                print("Transaction categorizer model loaded successfully.")
            except Exception as e:
                print(f"Error loading model: {e}")
                self.is_trained = False

    def _save_model(self):
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        joblib.dump((self.pipeline, self.label_encoder), self.model_path)
        print("Transaction categorizer model saved successfully.")

    def train(self, descriptions: list[str], category_names: list[str]):
        if not descriptions or not category_names:
            print("No data to train the categorizer model.")
            return

        # Encode category names to numerical labels
        self.label_encoder.fit(category_names)
        encoded_labels = self.label_encoder.transform(category_names)

        # Train the pipeline
        self.pipeline.fit(descriptions, encoded_labels)
        self.is_trained = True
        self._save_model()
        print("Transaction categorizer model trained and saved.")

    def predict(self, descriptions: list[str]) -> list[str]:
        if not self.is_trained:
            print("Model is not trained. Returning empty predictions.")
            return ["Прочее"] * len(descriptions) # Return a default if not trained
        
        if not descriptions:
            return []

        predictions_encoded = self.pipeline.predict(descriptions)
        predictions_names = self.label_encoder.inverse_transform(predictions_encoded)
        return predictions_names.tolist()

    def predict_proba(self, descriptions: list[str]) -> list[float]:
        if not self.is_trained or not hasattr(self.pipeline['clf'], 'predict_proba'):
            return [0.0] * len(descriptions)
        if not descriptions:
            return []
        return self.pipeline.predict_proba(descriptions).max(axis=1).tolist()

if __name__ == '__main__':
    # Example Usage and Testing
    categorizer = TransactionCategorizer(model_path="../../test_model.joblib")

    # Dummy data for training
    training_descriptions = [
        "Покупка продуктов в Пятерочке",
        "Обед в кафе у дома",
        "Бензин на АЗС Газпром",
        "Покупка одежды в магазине ZARA",
        "Оплата интернета",
        "Покупка кофе",
        "Ужин в ресторане",
        "Оплата мобильной связи",
        "Билеты в кино",
        "Зарплата",
        "Возврат долга"
    ]
    training_categories = [
        "Еда", "Еда", "Транспорт", "Одежда", "Коммунальные услуги",
        "Еда", "Еда", "Коммунальные услуги", "Развлечения", "Доход", "Доход"
    ]

    # Train the model
    categorizer.train(training_descriptions, training_categories)

    # Test predictions
    test_descriptions = [
        "Покупка в супермаркете Ашан",
        "Ужин с друзьями в ресторане",
        "Пополнение баланса телефона",
        "Оплата проезда",
        "Подарок другу"
    ]

    predicted_categories = categorizer.predict(test_descriptions)
    print("\nPredicted Categories:")
    for desc, cat in zip(test_descriptions, predicted_categories):
        print(f"Description: '{desc}' -> Predicted Category: '{cat}'")

    # Test with an untrained model (should return default)
    untrained_categorizer = TransactionCategorizer("../../untrained_model.joblib")
    untrained_predictions = untrained_categorizer.predict(["Новая транзакция"])
    print(f"\nUntrained model prediction: {untrained_predictions}")

    # Clean up test model files
    if os.path.exists("../../test_model.joblib"):
        os.remove("../../test_model.joblib")
    if os.path.exists("../../untrained_model.joblib"):
        os.remove("../../untrained_model.joblib")
