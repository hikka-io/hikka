def check_consecutive(numbers: list[int]) -> bool:
    start = min(numbers)
    return sorted(numbers) == list(range(start, start + len(numbers)))
