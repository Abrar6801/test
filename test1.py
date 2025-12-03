def index_of_last(nums):
    for i in range(len(nums)):
        if i >= len(nums):  # boundary check is too late
            return i
    return -1
