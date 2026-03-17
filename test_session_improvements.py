#!/usr/bin/env python3
"""Test the new session schema with all improvements"""
from app.models.session_model import SessionBase
from datetime import datetime

# Test: créer une session avec tous les nouveaux champs
session = SessionBase(
    session_name='Advanced AI Course',
    description='Testing new schema with all improvements',
    start_time=datetime.now(),
    formateur_name='Dr. Smith',
    formateur_id='507f1f77bcf86cd799439010',
    participants=['507f1f77bcf86cd799439011', '507f1f77bcf86cd799439012'],
    organization_id='ISEN-Ouest',
    group_id='AI-Advanced-2024'
)

print('✅ SessionBase créé avec succès!')
print('\n📋 Champs présents:')
print(f'  ✓ session_name: {session.session_name}')
print(f'  ✓ formateur_name: {session.formateur_name}')
print(f'  ✓ formateur_id: {session.formateur_id} (NEW - Issue 2)')
print(f'  ✓ participants: {session.participants} (NEW - Issue 3)')
print(f'  ✓ organization_id: {session.organization_id} (NEW - Issue 1)')
print(f'  ✓ group_id: {session.group_id} (NEW - Issue 1)')

print('\n' + '='*60)
print('✨ Toutes les 3 améliorations sont maintenant implémentées!')
print('='*60)
