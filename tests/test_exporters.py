"""Тесты для модуля exporters/"""
import pytest
import os
import tempfile
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from exporters.base import BaseExporter
from exporters.csv_exporter import CsvExporter


SAMPLE_LINKS = [
    {
        'category': 'технологии',
        'title': 'Python Tutorial',
        'url': 'https://github.com/user/repo',
        'date': '2025-01-01',
        'domain': 'github.com',
        'description': 'A great Python tutorial',
        'source_dialog': 'Избранное',
        'tags': ['python', 'tutorial']
    },
    {
        'category': 'новости',
        'title': 'Breaking News',
        'url': 'https://news.example.com/article',
        'date': '2025-01-02',
        'domain': 'news.example.com',
        'description': '',
        'source_dialog': 'Избранное',
        'tags': []
    }
]


class TestBaseExporterPrepareData:
    def test_prepare_data_returns_list(self, tmp_path):
        exporter = CsvExporter(str(tmp_path / 'test.csv'))
        result = exporter.prepare_data(SAMPLE_LINKS)
        assert isinstance(result, list)

    def test_prepare_data_length(self, tmp_path):
        exporter = CsvExporter(str(tmp_path / 'test.csv'))
        result = exporter.prepare_data(SAMPLE_LINKS)
        assert len(result) == len(SAMPLE_LINKS)

    def test_prepare_data_has_required_keys(self, tmp_path):
        exporter = CsvExporter(str(tmp_path / 'test.csv'))
        result = exporter.prepare_data(SAMPLE_LINKS)
        required_keys = {'category', 'title', 'url', 'date', 'domain', 'description', 'source_dialog', 'tags'}
        for item in result:
            assert required_keys.issubset(item.keys())

    def test_prepare_data_truncates_title(self, tmp_path):
        exporter = CsvExporter(str(tmp_path / 'test.csv'))
        long_title_link = [{
            'category': 'тест',
            'title': 'A' * 300,
            'url': 'https://example.com',
            'date': None,
            'domain': 'example.com',
            'description': '',
            'source_dialog': '',
            'tags': []
        }]
        result = exporter.prepare_data(long_title_link)
        assert len(result[0]['title']) <= 200


class TestCsvExporter:
    def test_export_creates_file(self, tmp_path):
        csv_path = str(tmp_path / 'test.csv')
        exporter = CsvExporter(csv_path)
        exporter.export(SAMPLE_LINKS)
        assert os.path.exists(csv_path)

    def test_export_file_not_empty(self, tmp_path):
        csv_path = str(tmp_path / 'test.csv')
        exporter = CsvExporter(csv_path)
        exporter.export(SAMPLE_LINKS)
        assert os.path.getsize(csv_path) > 0

    def test_export_empty_list(self, tmp_path):
        csv_path = str(tmp_path / 'test.csv')
        exporter = CsvExporter(csv_path)
        exporter.export([])
        assert os.path.exists(csv_path)
