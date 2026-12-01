#!/usr/bin/env python
"""Simple script to run all days"""
from app import run_local_demo

for day in range(1, 22):
    print(f"\n{'='*80}")
    print(f"DAY {day}")
    print(f"{'='*80}")
    run_local_demo(day=day, verbose=False)
