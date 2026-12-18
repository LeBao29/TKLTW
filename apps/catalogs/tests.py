from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from .models import School, Major, Position, Skill


class CatalogTests(TestCase):
    def test_school_unique(self):
        School.objects.create(name='DUT')
        with self.assertRaises(IntegrityError), transaction.atomic():
            School.objects.create(name='DUT')

    def test_major_unique_per_school_and_protect(self):
        a = School.objects.create(name='A')
        b = School.objects.create(name='B')
        Major.objects.create(school=a, name='IT')
        Major.objects.create(school=b, name='IT')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Major.objects.create(school=a, name='IT')
        with self.assertRaises(ProtectedError):
            a.delete()

    def test_position_and_skill_unique(self):
        for model, key in [(Position, 'field'), (Skill, 'category')]:
            model.objects.create(name='Python', **{key: 'A'})
            model.objects.create(name='Python', **{key: 'B'})
            with self.assertRaises(IntegrityError), transaction.atomic():
                model.objects.create(name='Python', **{key: 'A'})

    def test_validation(self):
        with self.assertRaises(ValidationError):
            Skill(name='   ', category='IT').full_clean()
        obj = Position(name=' Developer ', field=' IT ')
        obj.full_clean()
        self.assertEqual((obj.name, obj.field), ('Developer', 'IT'))
