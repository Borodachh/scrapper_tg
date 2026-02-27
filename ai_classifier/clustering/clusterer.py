from typing import List, Dict, Any, Tuple
import numpy as np
from sklearn.cluster import KMeans, DBSCAN
from sklearn.metrics import silhouette_score
import pickle
import os


class TextClusterer:
    def __init__(self, min_clusters: int = 3, max_clusters: int = 15):
        self.min_clusters = min_clusters
        self.max_clusters = max_clusters
        self.model = None
        self.n_clusters = None
        self.labels = None
        self._best_model = None  # кэш лучшей модели из find_optimal_clusters

    def find_optimal_clusters(self, vectors: Any) -> int:
        best_score = -1
        best_k = 8
        best_model = None

        if hasattr(vectors, 'toarray'):
            vectors_array = vectors.toarray()
        else:
            vectors_array = vectors

        n_samples = vectors_array.shape[0]

        if n_samples < self.min_clusters:
            return min(3, n_samples)

        max_test_k = min(self.max_clusters, n_samples // 2)

        for k in range(self.min_clusters, max_test_k + 1):
            try:
                kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
                labels = kmeans.fit_predict(vectors_array)

                if len(set(labels)) > 1:
                    score = silhouette_score(vectors_array, labels)

                    if score > best_score:
                        best_score = score
                        best_k = k
                        best_model = kmeans  # сохраняем лучшую модель
            except Exception as e:
                print(f"Ошибка при тестировании k={k}: {e}")
                continue

        self._best_model = best_model  # кэшируем
        return best_k

    def cluster(self, vectors: Any, n_clusters: int = None) -> np.ndarray:
        if hasattr(vectors, 'toarray'):
            vectors_array = vectors.toarray()
        else:
            vectors_array = vectors

        if n_clusters is None:
            n_clusters = self.find_optimal_clusters(vectors)
            # Переиспользуем уже обученную лучшую модель
            if self._best_model is not None:
                self.model = self._best_model
                self.labels = self.model.labels_
                self.n_clusters = n_clusters
                print(f"Кластеризация завершена: {n_clusters} кластеров")
                return self.labels

        self.model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        self.labels = self.model.fit_predict(vectors_array)
        self.n_clusters = n_clusters

        print(f"Кластеризация завершена: {n_clusters} кластеров")

        return self.labels
    
    def get_cluster_labels(self) -> np.ndarray:
        if self.labels is None:
            raise ValueError("Clustering not performed. Call cluster() first.")
        return self.labels
    
    def get_cluster_centers(self) -> np.ndarray:
        if self.model is None:
            raise ValueError("Model not fitted.")
        return self.model.cluster_centers_
    
    def get_cluster_distribution(self) -> Dict[int, int]:
        if self.labels is None:
            raise ValueError("Clustering not performed.")
        
        unique, counts = np.unique(self.labels, return_counts=True)
        return dict(zip(unique.tolist(), counts.tolist()))
    
    def filter_small_clusters(self, min_size: int = 3) -> List[int]:
        if self.labels is None:
            raise ValueError("Clustering not performed.")
        
        distribution = self.get_cluster_distribution()
        small_clusters = [cid for cid, count in distribution.items() if count < min_size]
        
        print(f"Найдено {len(small_clusters)} малых кластеров (< {min_size} элементов)")
        return small_clusters
    
    def save_model(self, path: str) -> None:
        if self.model is None:
            raise ValueError("No model to save.")
        
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        model_data = {
            'model': self.model,
            'n_clusters': self.n_clusters,
            'labels': self.labels
        }
        
        with open(path, 'wb') as f:
            pickle.dump(model_data, f)
        
        print(f"Модель кластеризации сохранена в {path}")
    
    def load_model(self, path: str) -> None:
        if not os.path.exists(path):
            raise FileNotFoundError(f"Model file not found: {path}")
        
        with open(path, 'rb') as f:
            model_data = pickle.load(f)
        
        self.model = model_data['model']
        self.n_clusters = model_data['n_clusters']
        self.labels = model_data['labels']
        
        print(f"Модель кластеризации загружена из {path}")