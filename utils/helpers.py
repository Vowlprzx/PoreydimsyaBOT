# -*- coding: utf-8 -*-
def calculate_level(exp):
    thresholds = [(1, 0), (2, 100), (3, 300), (4, 600), (5, 1000), (6, 1600), (7, 2400), (8, 3500), (9, 4900), (10, 6700)]
    level = 1
    for lvl, threshold in thresholds:
        if exp >= threshold:
            level = lvl
    return level

def progress_to_next_level(exp):
    thresholds = [(1, 0), (2, 100), (3, 300), (4, 600), (5, 1000), (6, 1600), (7, 2400), (8, 3500), (9, 4900), (10, 6700)]
    current_level = calculate_level(exp)
    if current_level >= 10:
        return (exp, exp)
    current_threshold = 0
    next_threshold = exp
    for lvl, th in thresholds:
        if lvl == current_level:
            current_threshold = th
        if lvl == current_level + 1:
            next_threshold = th
            break
    return (exp - current_threshold, next_threshold - current_threshold)

def progress_bar(current, total, length=8):
    if total <= 0:
        return "▰" * length
    filled = int((current / total) * length)
    return "▰" * max(0, min(length, filled)) + "▱" * (length - max(0, min(length, filled)))