from typing import List, Dict, Any
import pickle
import os
import nltk
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
import re
from .base import BaseClassifier


class LocalClassifier(BaseClassifier):
    def __init__(self, categories: List[str] = None):
        self.categories = categories or [
            'технологии', 'новости', 'образование', 'развлечения',
            'бизнес', 'наука', 'здоровье', 'путешествия', 'еда', 'финансы', 'разное'
        ]
        self.model = None
        self.vectorizer = None
        self._download_nltk_data()
    
    def _download_nltk_data(self):
        try:
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            nltk.download('punkt', quiet=True)
        try:
            nltk.data.find('corpora/stopwords')
        except LookupError:
            nltk.download('stopwords', quiet=True)
    
    def _preprocess_text(self, text: str) -> str:
        if not text:
            return ''
        
        text = str(text).lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    def _prepare_features(self, data: List[Dict[str, Any]]) -> List[str]:
        features = []
        for item in data:
            text_parts = []
            
            if item.get('text'):
                text_parts.append(item['text'])
            if item.get('title'):
                text_parts.append(item['title'])
            if item.get('description'):
                text_parts.append(item['description'])
            if item.get('url'):
                text_parts.append(item['url'])
            
            combined = ' '.join(text_parts)
            features.append(self._preprocess_text(combined))
        
        return features
    
    def train(self, data: List[Dict[str, Any]]) -> None:
        if not data:
            raise ValueError("No training data provided")
        
        features = self._prepare_features(data)
        labels = [item['category'] for item in data]
        
        X_train, X_test, y_train, y_test = train_test_split(
            features, labels, test_size=0.2, random_state=42
        )
        
        self.model = Pipeline([
            ('tfidf', TfidfVectorizer(
                max_features=5000,
                ngram_range=(1, 2),
                stop_words=None
            )),
            ('clf', LinearSVC(
                C=1.0,
                max_iter=1000,
                dual='auto'
            ))
        ])
        
        self.model.fit(X_train, y_train)
        
        score = self.model.score(X_test, y_test)
        print(f"Модель обучена. Точность на тестовой выборке: {score:.2%}")
    
    def classify(self, text: str, url: str, **kwargs) -> Dict[str, Any]:
        if self.model is None:
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'none'
            }
        
        combined = f"{text} {url} {kwargs.get('title', '')} {kwargs.get('description', '')}"
        processed = self._preprocess_text(combined)
        
        try:
            decision = self.model.decision_function([processed])[0]
            probabilities = self._decision_to_proba(decision)
            
            max_idx = probabilities.argmax()
            confidence = float(probabilities[max_idx])
            category = self.model.classes_[max_idx]
            
            return {
                'category': category,
                'confidence': confidence,
                'method': 'local'
            }
        except Exception as e:
            print(f"Ошибка классификации: {e}")
            return {
                'category': 'разное',
                'confidence': 0.0,
                'method': 'local'
            }
    
    def classify_batch(self, items: List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]:
        """
        Классифицирует список элементов батчем с использованием sklearn.
        """
        if self.model is None:
            return [
                {
                    'category': 'разное',
                    'confidence': 0.0,
                    'method': 'none'
                }
                for _ in items
            ]
        
        # Подготавливаем признаки для всех элементов сразу
        features = []
        for item in items:
            combined = (
                f"{item.get('text', '')} "
                f"{item.get('url', '')} "
                f"{item.get('title', '')} "
                f"{item.get('description', '')}"
            )
            features.append(self._preprocess_text(combined))
        
        try:
            # Получаем decision function для всех элементов сразу
            decisions = self.model.decision_function(features)
            
            results = []
            for decision in decisions:
                probabilities = self._decision_to_proba(decision)
                max_idx = probabilities.argmax()
                confidence = float(probabilities[max_idx])
                category = self.model.classes_[max_idx]
                
                results.append({
                    'category': category,
                    'confidence': confidence,
                    'method': 'local'
                })
            
            return results
        except Exception as e:
            print(f"Ошибка пакетной классификации: {e}")
            return [
                {
                    'category': 'разное',
                    'confidence': 0.0,
                    'method': 'local'
                }
                for _ in items
            ]
    
    def _decision_to_proba(self, decision):
        import numpy as np
        decision = np.array(decision)
        # softmax для многоклассовой задачи
        exp_d = np.exp(decision - decision.max())
        return exp_d / exp_d.sum()
    
    def save_model(self, path: str) -> None:
        if self.model is None:
            raise ValueError("No model to save")
        
        dir_path = os.path.dirname(path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        
        model_data = {
            'model': self.model,
            'categories': self.categories
        }
        
        with open(path, 'wb') as f:
            pickle.dump(model_data, f)
        
        print(f"Модель сохранена в {path}")
    
    def load_model(self, path: str) -> None:
        if not os.path.exists(path):
            raise FileNotFoundError(f"Model file not found: {path}")
        
        with open(path, 'rb') as f:
            model_data = pickle.load(f)
        
        self.model = model_data['model']
        self.categories = model_data['categories']
        
        print(f"Модель загружена из {path}")