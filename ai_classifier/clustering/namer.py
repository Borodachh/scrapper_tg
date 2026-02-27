from collections import Counter
from typing import List, Dict, Any
import yaml
from .vectorizer import TextVectorizer


class ClusterNamer:
    PREDEFINED_CATEGORIES = {
        'технологии': ['tech', 'dev', 'code', 'programming', 'software', 'ai', 'ml', 'data science', 'github', 'python', 'react', 'javascript'],
        'новости': ['news', 'breaking', 'update', 'report', 'article', 'press'],
        'образование': ['learn', 'course', 'tutorial', 'education', 'study', 'guide', 'how to', 'lesson'],
        'развлечения': ['entertainment', 'game', 'music', 'movie', 'video', 'fun', 'play', 'sport'],
        'бизнес': ['business', 'finance', 'marketing', 'startup', 'crypto', 'stock', 'money', 'invest'],
        'наука': ['science', 'research', 'study', 'paper', 'journal', 'nature', 'experiment'],
        'здоровье': ['health', 'medical', 'fitness', 'wellness', 'medicine', 'doctor', 'hospital'],
        'путешествия': ['travel', 'trip', 'tour', 'hotel', 'flight', 'vacation'],
        'еда': ['food', 'recipe', 'cook', 'restaurant', 'cafe', 'ingredient', 'dish'],
        'финансы': ['finance', 'money', 'bank', 'invest', 'crypto', 'trading']
    }
    
    def __init__(self):
        self.vectorizer = TextVectorizer()
        self.auto_categories = {}
    
    def name_clusters(
        self,
        texts_by_cluster: Dict[int, List[str]],
        vectorizer: TextVectorizer,
        min_keywords: int = 5
    ) -> Dict[int, Dict[str, Any]]:
        cluster_info = {}
        
        for cluster_id, texts in texts_by_cluster.items():
            combined_text = ' '.join(texts)
            
            if vectorizer.vectorizer:
                vectors = vectorizer.transform([combined_text])
                keywords = vectorizer.get_top_keywords_for_document(vectors, top_n=min_keywords)
                keywords = [kw[0] for kw in keywords]
            else:
                keywords = self._extract_simple_keywords(combined_text, min_keywords)
            
            category_name = self._match_to_predefined_category(keywords)
            
            cluster_info[cluster_id] = {
                'name': category_name,
                'keywords': keywords,
                'count': len(texts)
            }
        
        self.auto_categories = cluster_info
        return cluster_info
    
    def _match_to_predefined_category(self, keywords: List[str]) -> str:
        best_match = 'разное'
        best_score = 0
        
        for category, category_keywords in self.PREDEFINED_CATEGORIES.items():
            score = 0
            for kw in keywords:
                for cat_kw in category_keywords:
                    if kw.lower() == cat_kw.lower():
                        score += 3
                        break
                    elif kw.lower() in cat_kw.lower() or cat_kw.lower() in kw.lower():
                        score += 2
                        break
            
            if score > best_score:
                best_score = score
                best_match = category
        
        if best_score < 2:
            generated_name = self._generate_name_from_keywords(keywords)
            if generated_name:
                return generated_name
        
        return best_match
    
    def _generate_name_from_keywords(self, keywords: List[str]) -> str:
        meaningful_keywords = [kw for kw in keywords[:3] if len(kw) > 2]
        
        if not meaningful_keywords:
            return 'разное'
        
        name = ' '.join(meaningful_keywords).capitalize()
        return name
    
    def _extract_simple_keywords(self, text: str, top_n: int = 10) -> List[str]:
        words = str(text).lower().split()
        word_counts = Counter(words)
        
        stopwords = {'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can', 'had',
                    'her', 'was', 'one', 'our', 'out', 'with', 'this', 'that', 'from',
                    'как', 'и', 'в', 'на', 'с', 'для', 'что', 'это', 'по', 'к'}
        
        filtered_words = [(word, count) for word, count in word_counts.items() 
                         if len(word) > 2 and word not in stopwords]
        
        filtered_words.sort(key=lambda x: x[1], reverse=True)
        
        return [word for word, count in filtered_words[:top_n]]
    
    def save_categories(self, path: str, cluster_info: Dict[int, Dict[str, Any]], links_count: int) -> None:
        from datetime import datetime
        
        data = {
            'training_date': datetime.now().isoformat(),
            'total_links': links_count,
            'clusters': len(cluster_info),
            'categories': []
        }
        
        for cluster_id, info in cluster_info.items():
            data['categories'].append({
                'id': cluster_id,
                'name': info['name'],
                'keywords': info['keywords'],
                'count': info['count']
            })
        
        with open(path, 'w', encoding='utf-8') as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
        
        print(f"Категории сохранены в {path}")
    
    def load_categories(self, path: str) -> Dict[str, str]:
        if not path.endswith('.yaml'):
            path = path.replace('.json', '.yaml')
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            category_mapping = {}
            for cat_data in data.get('categories', []):
                category_mapping[cat_data['id']] = cat_data['name']
            
            return category_mapping
        except FileNotFoundError:
            print(f"Файл категорий не найден: {path}")
            return {}
        except Exception as e:
            print(f"Ошибка загрузки категорий: {e}")
            return {}