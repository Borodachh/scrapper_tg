from typing import List, Dict, Any
import os
from datetime import datetime
import numpy as np
import yaml
from .clustering import TextVectorizer, TextClusterer, ClusterNamer
from .hybrid_classifier import HybridClassifier


class ClassifierTrainer:
    def __init__(
        self,
        min_links: int = 100,
        models_dir: str = 'ai_classifier/models',
        categories_file: str = 'ai_classifier/auto_categories.yaml'
    ):
        self.min_links = min_links
        self.models_dir = models_dir
        self.categories_file = categories_file
        self.vectorizer = TextVectorizer()
        self.clusterer = TextClusterer()
        self.namer = ClusterNamer()
        
        os.makedirs(models_dir, exist_ok=True)
    
    def train_from_scratch(self, links: List[Dict[str, Any]]) -> Dict[str, Any]:
        if len(links) < self.min_links:
            print(f"Недостаточно ссылок для кластеризации. Требуется минимум {self.min_links}, найдено {len(links)}")
            print("Используем базовую классификацию.")
            return {'status': 'insufficient_data', 'method': 'basic'}
        
        total = len(links)
        print(f"\nНачинаем обучение на {total} ссылках...")
        
        print("[1/5] Подготовка текстов...")
        texts = self._prepare_texts(links)
        print(f"   ✓ Подготовлено {len(texts)} текстов")
        
        print("[2/5] Векторизация текстов...")
        vectors = self.vectorizer.fit_transform(texts)
        print(f"   ✓ Векторизация завершена (размерность: {vectors.shape})")
        
        print("[3/5] Кластеризация...")
        cluster_labels = self.clusterer.cluster(vectors)
        unique_clusters = len(set(cluster_labels))
        print(f"   ✓ Найдено {unique_clusters} кластеров")
        
        print("[4/5] Именование кластеров...")
        texts_by_cluster = self._group_texts_by_cluster(texts, cluster_labels)
        cluster_info = self.namer.name_clusters(texts_by_cluster, self.vectorizer)
        print(f"   ✓ Кластеры именованы")
        
        small_clusters = self._filter_small_clusters(cluster_info, cluster_labels, links)

        training_data = self._prepare_training_data(links, cluster_labels, cluster_info)

        print("[5/5] Обучение классификатора...")
        classifier = HybridClassifier()
        classifier.train(training_data)
        print("   ✓ Классификатор обучен")

        model_path = os.path.join(self.models_dir, 'classifier_model.pkl')
        classifier.save_model(model_path)

        cluster_model_path = os.path.join(self.models_dir, 'clusterer_model.pkl')
        self.clusterer.save_model(cluster_model_path)

        self.namer.save_categories(self.categories_file, cluster_info, len(links))

        return {
            'status': 'success',
            'clusters': len(cluster_info),
            'model_path': model_path,
            'categories_file': self.categories_file,
            'small_clusters': small_clusters,
            'cluster_info': cluster_info
        }
    
    def _prepare_texts(self, links: List[Dict[str, Any]]) -> List[str]:
        texts = []
        for link in links:
            parts = []
            if link.get('title'):
                parts.append(link['title'])
            if link.get('description'):
                parts.append(link['description'])
            if link.get('text'):
                parts.append(link['text'])
            if link.get('url'):
                parts.append(link['url'])
            texts.append(' '.join(parts))
        return texts
    
    def _group_texts_by_cluster(self, texts: List[str], labels: np.ndarray) -> Dict[int, List[str]]:
        grouped = {}
        for text, label in zip(texts, labels):
            if label not in grouped:
                grouped[label] = []
            grouped[label].append(text)
        return grouped
    
    def _filter_small_clusters(self, cluster_info: Dict, labels: np.ndarray, links: List[Dict]) -> List[int]:
        small_cluster_ids = self.clusterer.filter_small_clusters(min_size=3)

        for cluster_id in small_cluster_ids:
            if cluster_id in cluster_info:
                print(f"Кластер {cluster_id} ('{cluster_info[cluster_id]['name']}') отмечен как 'разное' (мало элементов)")
                cluster_info[cluster_id]['name'] = 'разное'

        return small_cluster_ids
    
    def _prepare_training_data(
        self,
        links: List[Dict[str, Any]],
        labels: np.ndarray,
        cluster_info: Dict[int, Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        training_data = []
        
        for link, label in zip(links, labels):
            category_name = cluster_info.get(label, {}).get('name', 'разное')
            
            training_data.append({
                'text': link.get('text', ''),
                'url': link.get('url', ''),
                'title': link.get('title', ''),
                'description': link.get('description', ''),
                'category': category_name
            })
        
        return training_data
    
    def retrain(self, new_links: List[Dict[str, Any]], old_classifier: HybridClassifier = None) -> Dict[str, Any]:
        print("\nПереобучение классификатора...")
        
        combined_links = new_links
        
        if old_classifier:
            old_categories_file = self.categories_file
            if os.path.exists(old_categories_file):
                print("Загрузка существующих категорий...")
        
        return self.train_from_scratch(combined_links)
    
    def load_classifier(self, model_path: str = None) -> HybridClassifier:
        if model_path is None:
            model_path = os.path.join(self.models_dir, 'classifier_model.pkl')
        
        classifier = HybridClassifier()
        
        if os.path.exists(model_path):
            try:
                classifier.load_model(model_path)
                print(f"Классификатор загружен из {model_path}")
            except Exception as e:
                print(f"Ошибка загрузки классификатора: {e}")
                print("Создан новый классификатор.")
        else:
            print(f"Модель не найдена ({model_path}). Создан новый классификатор.")
        
        return classifier
    
    def get_categories(self) -> Dict[int, str]:
        if os.path.exists(self.categories_file):
            return self.namer.load_categories(self.categories_file)
        return {}
    
    def print_category_summary(self):
        if not os.path.exists(self.categories_file):
            print("Файл категорий не найден.")
            return

        with open(self.categories_file, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        print(f"\n=== ИНФОРМАЦИЯ О КАТЕГОРИЯХ ===")
        print(f"Дата обучения: {data.get('training_date', 'N/A')}")
        print(f"Всего ссылок: {data.get('total_links', 0)}")
        print(f"Количество кластеров: {data.get('clusters', 0)}")
        print(f"\nКатегории:\n")
        
        for cat_data in data.get('categories', []):
            print(f"  {cat_data['name']}: {cat_data['count']} ссылок")
            print(f"    Ключевые слова: {', '.join(cat_data['keywords'][:5])}")
            print()