"""Integer cut for binary decisions, hard implications and disagreement costs."""

from collections import deque


def maximize(gains, implies, differences):
    """Return the maximum gain net of disagreements, with one assignment.

    A selected node is on the source side. An implication i -> j disallows
    selecting i alone. Each (i, j, cost) charges either kind of disagreement.
    """
    size = len(gains)
    source, sink = size, size + 1
    neighbors = [[] for _ in range(size + 2)]
    ends, residual = [], []

    def edge(i, j, cap, reverse=0):
        if i == j or not (0 <= i < len(neighbors) and 0 <= j < len(neighbors)):
            raise ValueError("Bad arc endpoints")
        if type(cap) is not int or type(reverse) is not int or min(cap, reverse) < 0:
            raise ValueError("Capacities must be nonnegative integers")
        neighbors[i].append(len(ends))
        neighbors[j].append(len(ends) + 1)
        ends.extend((j, i))
        residual.extend((cap, reverse))

    positive = sum(v for v in gains if v > 0)
    for i, value in enumerate(gains):
        if value > 0:
            edge(source, i, value)
        elif value < 0:
            edge(i, sink, -value)
    # The empty selection already costs only 'positive'.
    for i, j in implies:
        edge(i, j, positive + 1)
    for i, j, fee in differences:
        edge(i, j, fee, fee)
    initial = residual.copy()

    # Push-relabel. Initially saturate source arcs. Reverse distances to the
    # sink provide valid heights even for components cut off from the sink.
    excess = [0] * (size + 2)
    active = deque()
    for e in neighbors[source]:
        j = ends[e]
        excess[source] -= residual[e]
        excess[j] += residual[e]
        residual[e ^ 1], residual[e] = residual[e], 0
        active.append(j)

    def relabel():
        h = [None] * (size + 2)
        h[sink], h[source] = 0, size + 2
        for target in (sink, source):
            queue = deque([target])
            while queue:
                j = queue.popleft()
                for e in neighbors[j]:
                    i = ends[e]
                    if residual[e ^ 1] and h[i] is None:
                        h[i] = h[j] + 1
                        queue.append(i)
        h = [d if d is not None else 2 * size + 4 for d in h]
        return h, [0] * size

    height, cursor = relabel()
    work = 0
    while active:
        i = active.popleft()
        row = neighbors[i]
        while excess[i]:
            if cursor[i] == len(row):
                height[i] = 1 + min(height[ends[e]] for e in row if residual[e])
                cursor[i] = 0
                work += len(row)
            e = row[cursor[i]]
            j = ends[e]
            work += 1
            if residual[e] and height[i] == height[j] + 1:
                amount = min(excess[i], residual[e])
                if j < size and excess[j] == 0:
                    active.append(j)
                excess[i] -= amount
                excess[j] += amount
                residual[e] -= amount
                residual[e ^ 1] += amount
            else:
                cursor[i] += 1
        if work > 4 * len(ends):
            height, cursor = relabel()
            work = 0

    selected = {source}
    queue = deque(selected)
    while queue:
        for e in neighbors[queue.popleft()]:
            if residual[e] and ends[e] not in selected:
                selected.add(ends[e])
                queue.append(ends[e])

    capacity = 0
    for i, row in enumerate(neighbors):
        for e in row:
            if residual[e] < 0 or residual[e] + residual[e ^ 1] != initial[e] + initial[e ^ 1]:
                raise ArithmeticError("Invalid flow")
            if i in selected and ends[e] not in selected:
                capacity += initial[e]
        balance = sum(residual[e] - initial[e] for e in row)
        if balance != (excess[sink] if i == sink else -excess[sink] if i == source else 0):
            raise ArithmeticError("Flow imbalance")
    if sink in selected or capacity != excess[sink]:
        raise ArithmeticError("Cut does not certify maximum flow")
    return positive - capacity, tuple(i in selected for i in range(size))
