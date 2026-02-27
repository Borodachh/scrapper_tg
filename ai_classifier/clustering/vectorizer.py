from typing import List, Dict, Any
import nltk
from sklearn.feature_extraction.text import TfidfVectorizer
import re


class TextVectorizer:
    def __init__(self, max_features: int = 5000, ngram_range: tuple = (1, 2)):
        self.max_features = max_features
        self.ngram_range = ngram_range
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
    
    def fit_transform(self, texts: List[str]) -> Any:
        processed_texts = [self._preprocess_text(t) for t in texts]
        
        self.vectorizer = TfidfVectorizer(
            max_features=self.max_features,
            ngram_range=self.ngram_range,
            stop_words=None,
            lowercase=True
        )
        
        return self.vectorizer.fit_transform(processed_texts)
    
    def transform(self, texts: List[str]) -> Any:
        if self.vectorizer is None:
            raise ValueError("Vectorizer not fitted. Call fit_transform first.")
        
        processed_texts = [self._preprocess_text(t) for t in texts]
        return self.vectorizer.transform(processed_texts)
    
    def get_feature_names(self) -> List[str]:
        if self.vectorizer is None:
            raise ValueError("Vectorizer not fitted.")
        return self.vectorizer.get_feature_names_out().tolist()
    
    def get_top_keywords_for_document(self, doc_vector: Any, top_n: int = 10) -> List[tuple]:
        if self.vectorizer is None:
            raise ValueError("Vectorizer not fitted.")
        
        feature_names = self.vectorizer.get_feature_names_out()
        
        if hasattr(doc_vector, 'toarray'):
            doc_array = doc_vector.toarray()[0]
        else:
            doc_array = doc_vector[0]
        
        top_indices = doc_array.argsort()[-top_n:][::-1]
        
        return [(feature_names[i], doc_array[i]) for i in top_indices if doc_array[i] > 0]