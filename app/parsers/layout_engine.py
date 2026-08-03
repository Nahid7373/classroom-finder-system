from collections import defaultdict


class LayoutEngine:

    Y_TOLERANCE = 3

    @classmethod
    def build_rows(cls, page_words):

        rows = defaultdict(list)

        for word in page_words:

            matched_key = None

            for y in rows.keys():

                if abs(y - word["y0"]) <= cls.Y_TOLERANCE:
                    matched_key = y
                    break

            if matched_key is None:
                matched_key = word["y0"]

            rows[matched_key].append(word)

        ordered_rows = []

        for y in sorted(rows.keys()):

            row = sorted(
                rows[y],
                key=lambda w: w["x0"]
            )

            ordered_rows.append(row)

        return ordered_rows