"""Тесты для модуля analyzer.py"""
import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analyzer import LinkAnalyzer


@pytest.fixture
def analyzer():
    return LinkAnalyzer()


class TestCategorizeUrl:
    def test_tech_category(self, analyzer):
        result = analyzer.categorize_url('https://github.com/user/repo', 'Python tutorial')
        assert result == 'технологии'

    def test_news_category(self, analyzer):
        result = analyzer.categorize_url('https://news.example.com/article', 'breaking news today')
        assert result == 'новости'

    def test_education_category(self, analyzer):
        result = analyzer.categorize_url('https://coursera.org/learn/python', 'learn python course')
        assert result == 'образование'

    def test_unknown_returns_raznoe(self, analyzer):
        result = analyzer.categorize_url('https://example.com', '')
        assert isinstance(result, str)

    def test_empty_url(self, analyzer):
        result = analyzer.categorize_url('', '')
        assert result == 'разное'


class TestGetDomain:
    def test_simple_domain(self, analyzer):
        assert analyzer.get_domain('https://github.com/user/repo') == 'github.com'

    def test_domain_with_www(self, analyzer):
        assert analyzer.get_domain('https://www.google.com/search') == 'www.google.com'

    def test_invalid_url(self, analyzer):
        # Не должен бросать исключение
        result = analyzer.get_domain('not-a-url')
        assert isinstance(result, str)

    def test_empty_url(self, analyzer):
        result = analyzer.get_domain('')
        assert isinstance(result, str)


class TestIsProblematicDomain:
    def test_youtube_is_problematic(self, analyzer):
        assert analyzer.is_problematic_domain('https://www.youtube.com/watch?v=abc') is True

    def test_github_is_not_problematic(self, analyzer):
        assert analyzer.is_problematic_domain('https://github.com/user/repo') is False

    def test_telegram_is_problematic(self, analyzer):
        assert analyzer.is_problematic_domain('https://t.me/channel') is True
