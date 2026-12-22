# zigzag.py - zigzag scan of an 8x8 block, so the high-frequency
# coefficients (mostly zeros) end up together at the end for RLE.


class ZigZag:
    def _zigzag_order(self):
        # (row, col) positions of an 8x8 block in zigzag order.
        # Shared by zigzag and inverse_zigzag so the walk is written only once.
        row = 0
        col = 0
        order = []
        for i in range(64):
            order.append((row, col))
            # Diagonal going up
            if (row + col) % 2 == 0:
                if col == 7:
                    row += 1
                elif row == 0:
                    col += 1
                else:
                    row -= 1
                    col += 1
            # Diagonal going down
            else:
                if row == 7:
                    col += 1
                elif col == 0:
                    row += 1
                else:
                    row += 1
                    col -= 1
        return order

    def zigzag(self, matrix):
        result = []
        for row, col in self._zigzag_order():
            result.append(matrix[row][col])
        return result

    def inverse_zigzag(self, array):
        matrix = []
        for i in range(8):
            matrix.append([0] * 8)

        for i, (row, col) in enumerate(self._zigzag_order()):
            matrix[row][col] = array[i]

        return matrix
