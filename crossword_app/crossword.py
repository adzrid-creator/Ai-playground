"""
Crossword layout algorithm.
Places words on a grid by finding intersecting letters.
"""
from typing import Optional


GRID_SIZE = 21


def build_crossword(words_with_clues: list[dict]) -> dict:
    """
    Given a list of {"word": str, "clue": str} dicts,
    place them on a crossword grid and return layout metadata.
    """
    words = [w["word"].upper() for w in words_with_clues]
    clues = {w["word"].upper(): w["clue"] for w in words_with_clues}

    # Sort by length descending
    sorted_words = sorted(words, key=len, reverse=True)

    # Grid: None = empty
    grid = [[None] * GRID_SIZE for _ in range(GRID_SIZE)]

    placed = []  # list of dicts: word, row, col, direction

    def can_place(word, row, col, direction):
        length = len(word)
        if direction == "across":
            if col < 0 or col + length > GRID_SIZE:
                return False
            if row < 0 or row >= GRID_SIZE:
                return False
            # Check cell before word
            if col > 0 and grid[row][col - 1] is not None:
                return False
            # Check cell after word
            if col + length < GRID_SIZE and grid[row][col + length] is not None:
                return False
            for i, ch in enumerate(word):
                c = col + i
                cell = grid[row][c]
                if cell is not None and cell != ch:
                    return False
                # Check perpendicular adjacency (above/below)
                if cell is None:
                    if row > 0 and grid[row - 1][c] is not None:
                        # Only ok if this cell is an intersection point
                        # We'll allow if a placed word passes through here
                        # Actually: check no parallel adjacency
                        pass
                    if row < GRID_SIZE - 1 and grid[row + 1][c] is not None:
                        pass
            # Stricter parallel check: no adjacent parallel words
            for i, ch in enumerate(word):
                c = col + i
                if grid[row][c] is not None:
                    continue  # intersection point, ok
                # Check above
                if row > 0 and grid[row - 1][c] is not None:
                    # Check if there's an across word adjacent - find if the cell above
                    # is part of an across word
                    for p in placed:
                        if p["direction"] == "across" and p["row"] == row - 1:
                            if p["col"] <= c < p["col"] + len(p["word"]):
                                return False
                # Check below
                if row < GRID_SIZE - 1 and grid[row + 1][c] is not None:
                    for p in placed:
                        if p["direction"] == "across" and p["row"] == row + 1:
                            if p["col"] <= c < p["col"] + len(p["word"]):
                                return False
        else:  # down
            if row < 0 or row + length > GRID_SIZE:
                return False
            if col < 0 or col >= GRID_SIZE:
                return False
            if row > 0 and grid[row - 1][col] is not None:
                return False
            if row + length < GRID_SIZE and grid[row + length][col] is not None:
                return False
            for i, ch in enumerate(word):
                r = row + i
                cell = grid[r][col]
                if cell is not None and cell != ch:
                    return False
            # Stricter parallel check
            for i, ch in enumerate(word):
                r = row + i
                if grid[r][col] is not None:
                    continue
                if col > 0 and grid[r][col - 1] is not None:
                    for p in placed:
                        if p["direction"] == "down" and p["col"] == col - 1:
                            if p["row"] <= r < p["row"] + len(p["word"]):
                                return False
                if col < GRID_SIZE - 1 and grid[r][col + 1] is not None:
                    for p in placed:
                        if p["direction"] == "down" and p["col"] == col + 1:
                            if p["row"] <= r < p["row"] + len(p["word"]):
                                return False
        return True

    def score_placement(word, row, col, direction):
        """Score: more intersections = better."""
        score = 0
        for i, ch in enumerate(word):
            r = row + (i if direction == "down" else 0)
            c = col + (i if direction == "across" else 0)
            if grid[r][c] == ch:
                score += 3
        return score

    def place_word(word, row, col, direction):
        for i, ch in enumerate(word):
            r = row + (i if direction == "down" else 0)
            c = col + (i if direction == "across" else 0)
            grid[r][c] = ch
        placed.append({"word": word, "row": row, "col": col, "direction": direction})

    # Place first word horizontally in center
    first_word = sorted_words[0]
    start_col = (GRID_SIZE - len(first_word)) // 2
    start_row = GRID_SIZE // 2
    if can_place(first_word, start_row, start_col, "across"):
        place_word(first_word, start_row, start_col, "across")

    # Place remaining words
    for word in sorted_words[1:]:
        best = None
        best_score = -1

        # Try to intersect with already-placed words
        for p in placed:
            p_word = p["word"]
            p_row = p["row"]
            p_col = p["col"]
            p_dir = p["direction"]

            for wi, wch in enumerate(word):
                for pi, pch in enumerate(p_word):
                    if wch != pch:
                        continue
                    # Try perpendicular
                    if p_dir == "across":
                        # Place new word "down" intersecting at p_col+pi, p_row
                        c = p_col + pi
                        r = p_row - wi
                        if can_place(word, r, c, "down"):
                            s = score_placement(word, r, c, "down")
                            if s > best_score:
                                best_score = s
                                best = (word, r, c, "down")
                    else:  # p_dir == "down"
                        r = p_row + pi
                        c = p_col - wi
                        if can_place(word, r, c, "across"):
                            s = score_placement(word, r, c, "across")
                            if s > best_score:
                                best_score = s
                                best = (word, r, c, "across")

        if best:
            place_word(*best)
        # else: skip word if it can't be placed

    # Trim grid to content
    if not placed:
        return {"grid": [], "words": [], "size": 0}

    min_row = min(p["row"] for p in placed)
    max_row = max(p["row"] + (len(p["word"]) - 1 if p["direction"] == "down" else 0) for p in placed)
    min_col = min(p["col"] for p in placed)
    max_col = max(p["col"] + (len(p["word"]) - 1 if p["direction"] == "across" else 0) for p in placed)

    # Add 1-cell padding
    min_row = max(0, min_row - 1)
    min_col = max(0, min_col - 1)
    max_row = min(GRID_SIZE - 1, max_row + 1)
    max_col = min(GRID_SIZE - 1, max_col + 1)

    trimmed_height = max_row - min_row + 1
    trimmed_width = max_col - min_col + 1

    trimmed_grid = []
    for r in range(min_row, max_row + 1):
        row_data = []
        for c in range(min_col, max_col + 1):
            row_data.append(grid[r][c])
        trimmed_grid.append(row_data)

    # Adjust placed coordinates
    adjusted_placed = []
    for p in placed:
        adjusted_placed.append({
            "word": p["word"],
            "row": p["row"] - min_row,
            "col": p["col"] - min_col,
            "direction": p["direction"],
        })

    # Number the cells
    cell_numbers = {}
    number = 1
    for r in range(trimmed_height):
        for c in range(trimmed_width):
            if trimmed_grid[r][c] is None:
                continue
            # Does a word start here?
            starts_across = any(
                p["row"] == r and p["col"] == c and p["direction"] == "across"
                for p in adjusted_placed
            )
            starts_down = any(
                p["row"] == r and p["col"] == c and p["direction"] == "down"
                for p in adjusted_placed
            )
            if starts_across or starts_down:
                cell_numbers[(r, c)] = number
                number += 1

    # Build word list with numbers
    word_list = []
    for p in adjusted_placed:
        r, c = p["row"], p["col"]
        num = cell_numbers.get((r, c))
        if num is not None:
            word_list.append({
                "word": p["word"],
                "clue": clues.get(p["word"], ""),
                "row": r,
                "col": c,
                "direction": p["direction"],
                "number": num,
            })

    return {
        "grid": trimmed_grid,
        "words": word_list,
        "size": max(trimmed_height, trimmed_width),
    }
