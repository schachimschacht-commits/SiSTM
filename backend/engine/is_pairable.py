import networkx as nx
from backend.engine.satisfies_absolute_criteria import satisfies_absolute_criteria
from backend.engine.can_assign_colors import can_assign_colors
from backend.engine.check_no_rematch import check_no_rematch

def _can_get_paired(p1, p2):
    # Criterion: No rematches
    if not check_no_rematch(p1, p2):
        return False
    if not can_assign_colors(p1, p2):
        return False
    return True

def is_pairable(ListOfPlayers):
    N = len(ListOfPlayers)
    
    if not N % 2 == 0:
        print(f"N must be even")
        return False

    if N == 0:
        return True

    G = nx.Graph()
    G.add_nodes_from(range(N))

    for i in range(N):
        for j in range(i + 1, N):
            if _can_get_paired(ListOfPlayers[i], ListOfPlayers[j]):
                G.add_edge(i, j)


    matching = nx.algorithms.matching.max_weight_matching(
        G, maxcardinality=True
    )

    return len(matching) * 2 == N