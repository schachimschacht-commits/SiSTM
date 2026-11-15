
from typing import Tuple, List
from backend.engine.Player import Player
from backend.engine.Pairing import Pairing

from backend.engine.assign_colors_to_pair import assign_colors_to_pair

def how_perfect_is_candidate(candidate: List[Tuple[Player, Player]]) -> bool:
    """
    returns List of values, which describe how well the quality criteria are complied with
    
    a 0 means that a criteria is perfectly fullfilled, thus a list with only 0s gives the perfect candidate
    """

    
    cp = 0
    scp = 0
    #check qualtiy criteria
    for p1, p2 in candidate:
        color_pair = assign_colors_to_pair(p1, p2)
        whitep = color_pair.white
        blackp = color_pair.black
        #c5 minimise score of assignee of bye is at another position in the code
        #c6 minimise number of dowfloaters
        #c7 min scores of downfloaters
        #c8 is too complicated
        #c9 dealt with somewhere else?!
        #c10 and 11: we have no topscorers yet
        #c12 min nb who got there color preference (cp) and 
        #c13 min nb who got there strong color preference (scp)
        if whitep.color_preference() == 0:
            if whitep.color_streak()[0] == 'W':
                cp += 1
        if blackp.color_preference() == 0:
            if blackp.color_streak()[0] == 'B':
                cp += 1
        if whitep.color_preference()<0:
            cp += 1
            scp += 1
        if blackp.color_preference()>0:
            cp += 1
            scp += 1
        #14-21: far less important

    return [cp, scp]