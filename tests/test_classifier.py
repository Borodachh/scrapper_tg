"""Тесты для модуля ai_classifier/local_classifier.py"""
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai_classifier.local_classifier import LocalClassifier


@pytest.fixture
def classifier():
    return LocalClassifier()


class TestLocalClassifierWithoutModel:
    def test_classify_returns_dict(self, classifier):
        result = classifier.classify(text='python tutorial', url='https://github.com')
        assert isinstance(result, dict)

    def test_classify_has_required_keys(self, classifier):
        result = classifier.classify(text='python tutorial', url='https://github.com')
        assert 'category' in result
        assert 'confidence' in result
        assert 'method' in result

    def test_classify_without_model_returns_raznoe(self, classifier):
        result = classifier.classify(text='some text', url='https://example.com')
        assert result['category'] == 'разное'

    def test_classify_confidence_is_float(self, classifier):
        result = classifier.classify(text='some text', url='https://example.com')
        assert isinstance(result['confidence'], float)

    def test_classify_empty_text(self, classifier):
        result = classifier.classify(text='', url='')
        assert isinstance(result, dict)
        assert 'category' in result


class TestDecisionToProba:
    def test_softmax_sums_to_one(self, classifier):
        import numpy as np
        decision = np.array([1.0, 2.0, 3.0])
        proba = classifier._decision_to_proba(decision)
        assert abs(proba.sum() - 1.0) < 1e-6

    def test_softmax_all_positive(self, classifier):
        import numpy as np
        decision = np.array([1.0, -1.0, 0.5])
        proba = classifier._decision_to_proba(decision)
        assert all(p >= 0 for p in proba)

    def test_softmax_max_corresponds_to_max_decision(self, classifier):
        import numpy as np
        decision = np.array([1.0, 5.0, 2.0])
        proba = classifier._decision_to_proba(decision)
        assert proba.argmax() == 1  # индекс максимального значения


class TestLocalClassifierBatch:
    def test_classify_batch_returns_list(self, classifier):
        items = [
            {'text': 'python tutorial', 'url': 'https://github.com'},
            {'text': 'news article', 'url': 'https://news.com'}
        ]
        results = classifier.classify_batch(items)
        assert isinstance(results, list)
        assert len(results) == len(items)

    def test_classify_batch_has_required_keys(self, classifier):
        items = [
            {'text': 'python tutorial', 'url': 'https://github.com'}
        ]
        results = classifier.classify_batch(items)
        for result in results:
            assert 'category' in result
            assert 'confidence' in result
            assert 'method' in result

    def test_classify_batch_empty_list(self, classifier):
        results = classifier.classify_batch([])
        assert results == []

    def test_classify_batch_without_model(self, classifier):
        items = [
            {'text': 'python tutorial', 'url': 'https://github.com'},
            {'text': 'news article', 'url': 'https://news.com'}
        ]
        results = classifier.classify_batch(items)
        assert len(results) == len(items)
        assert all(r['category'] == 'разное' for r in results)
        assert all(r['method'] == 'none' for r in results)
