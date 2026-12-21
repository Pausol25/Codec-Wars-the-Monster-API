# rle.py - Run-Length Encoding (RLE). It stores (value, count) pairs
# instead of repeated values. Lossless.


class RLE:
    def rle(self, array):
        result = []
        if len(array) == 0:
            return result
        count = 1

        for i in range(1, len(array)):
            # count consecutive values
            if array[i] == array[i - 1]:
                count += 1
            else:
                result.append((array[i-1], count))
                count = 1

        # add the last group
        result.append((array[-1], count))

        return result

    def inverse_rle(self, array):
        result = []

        for value, count in array:
            # Repeat each value
            for i in range(count):
                result.append(value)

        return result
