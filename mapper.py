"""Component 2: map synthesized facts to business objects with scored evidence."""
from dataclasses import asdict, dataclass
from typing import Optional
import re

MAPPING = {
    'Person.name': 'name', 'Person.phone': 'phone', 'Person.email': 'email',
    'Person.education.name': 'course_name', 'Person.education.duration': 'duration',
    'Person.department.name': 'department_name',
}


@dataclass(frozen=True)
class Education:
    name: Optional[str]
    duration: Optional[str]


@dataclass(frozen=True)
class Department:
    name: Optional[str]


@dataclass(frozen=True)
class Person:
    source_id: Optional[int]
    name: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    education: Education
    department: Department


def score_field(target, fact):
    """Rule-based evidence scores, not calibrated probabilities."""
    value = fact['value']
    if value is None:
        return 0.0, 'missing', 'No source value is available.'
    if target == 'Person.email' and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
        return 0.0, 'invalid', 'Source value fails the basic email format check.'
    if target == 'Person.phone' and not re.fullmatch(r'\+?[0-9]{7,15}', value):
        return 0.0, 'invalid', 'Expected 7–15 digits with an optional leading plus.'
    if fact['notes']:
        return 0.6, 'review', ' '.join(fact['notes'])
    return 0.95, 'accepted', 'Explicit mapping with a nonempty value; applicable format checks passed.'


def map_records(records, threshold=0.8):
    if not 0 <= threshold <= 1:
        raise ValueError('Confidence threshold must be between 0 and 1.')
    results = []
    for record in records:
        fields = record['fields']
        values = {key: fact['value'] for key, fact in fields.items()}
        person = Person(record['source_id'], values['name'], values['phone'], values['email'],
                        Education(values['course_name'], values['duration']),
                        Department(values['department_name']))
        evidence = {}
        for target, source in MAPPING.items():
            fact = fields[source]
            score, status, reason = score_field(target, fact)
            evidence[target] = {'source_field': source, 'source_columns': fact['source_columns'],
                                'confidence': score, 'status': status, 'reason': reason}
        confidence = round(sum(item['confidence'] for item in evidence.values()) / len(evidence), 4)
        review = any(item['confidence'] < threshold or item['status'] != 'accepted'
                     for item in evidence.values())
        results.append({'business_object': asdict(person), 'confidence': confidence,
                        'needs_review': review, 'field_mappings': evidence})
    return results
