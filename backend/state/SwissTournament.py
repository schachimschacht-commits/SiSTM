"""
Swiss Tournament Management System
Updated to use FIDE pairing engine
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Set, Dict
import json
import random

from backend.bridge.integration_bridge import generate_pairings_for_gui
from backend.state.Player import Player
from backend.state.Game import Game


class SwissTournament:
    """Swiss system tournament manager with FIDE pairing"""
    
    def __init__(self, name: str, total_rounds: int, gui = None):
        self.gui = gui
        self.name = name
        self.total_rounds = total_rounds
        self.current_round = 0
        self.players: Dict[str, Player] = {}
        self.rounds: List[List[Game]] = []
        self.created_date = datetime.now().isoformat()
        self.tournament_started = False
        self.withdrawn_players: Set[str] = set()
        # FIDE C.04.3 Art. 5.1: drawn by lot before round 1, then fixed.
        # None for files saved before v1.3 (engine falls back to Black).
        self.initial_color: str | None = None
        
    def add_player(self, name: str, sex: str, rating: int, score: float) -> bool:
        """Add a player to the tournament"""
        if name in self.players:
            return False
        
        # Calculate TPN based on rating order
        tpn = 1
        for existing_player in self.players.values():
            if existing_player.rating > rating:
                tpn += 1
            elif existing_player.rating == rating:
                # Same rating, use alphabetical order
                if existing_player.name < name:
                    tpn += 1
        
        # Update TPNs of lower-rated players
        for existing_player in self.players.values():
            if existing_player.rating < rating:
                existing_player.tpn += 1
            elif existing_player.rating == rating and existing_player.name > name:
                existing_player.tpn += 1
        
        player = Player(name=name, rating=rating, sex=sex, tpn=tpn, score=score)

        if self.tournament_started:
            player.late_entry_missed_rounds = self.current_round
            self._apply_late_entry_padding(player)

        self.players[name] = player
        return True
    
    def remove_player(self, name: str) -> bool:
        """Remove a player (only before tournament starts)"""
        if self.tournament_started:
            return False
        
        if name not in self.players:
            return False
        
        # Update TPNs
        removed_tpn = self.players[name].tpn
        del self.players[name]
        
        for player in self.players.values():
            if player.tpn > removed_tpn:
                player.tpn -= 1
        
        return True
    
    def withdraw_player(self, name: str) -> bool:
        """Withdraw a player from future pairings"""
        if name not in self.players:
            return False
        
        self.withdrawn_players.add(name)
        return True
    
    def reinstate_player(self, name: str) -> bool:
        """Reinstate a withdrawn player"""
        if name not in self.players:
            return False
        
        if name in self.withdrawn_players:
            self.withdrawn_players.remove(name)
            return True
        
        return False
    
    def is_withdrawn(self, name: str) -> bool:
        """Check if a player is withdrawn"""
        return name in self.withdrawn_players
    
    def start_next_round(self) -> bool:
        """Start the next round using FIDE pairing engine"""
        if self.current_round >= self.total_rounds:
            return False
        
        self.tournament_started = True
        self.current_round += 1
        
        if self.current_round == 1:
            r = 0
            for p in self.players.values():
                p.rating = self.gui.get_rating_of_player(r, 2)
                p.sex = self.gui.get_sex_of_player(r, 1)
                r += 1
            # Ratings may have been corrected in the table since the
            # players were added; TPNs must follow (and stay fixed after).
            self._assign_tpns_by_rating()
            if self.initial_color is None:
                self.initial_color = random.choice(['W', 'B'])

        try:
            # Use FIDE pairing engine
            games = generate_pairings_for_gui(self)
            
            # Convert to Game objects
            round_games = []
            for game_dict in games:
                game = Game(
                    white=game_dict['white'],
                    black=game_dict['black'],
                    result=game_dict['result']
                )
                round_games.append(game)
                
                # If it's a bye, immediately process it
                if game.black == 'BYE' and game.result == '1-0':
                    white_player = self.players[game.white]
                    white_player.score += 1
                    white_player.opponents.append('bye')
                    white_player.colors.append('bye')
                    white_player.had_pairing_bye = True
            
            self.rounds.append(round_games)
            return True
            
        except Exception as e:
            print(f"Pairing failed: {e}")
            # Rollback
            self.current_round -= 1
            raise
    
    def enter_results(self, results: Dict[int, str]):
        """Enter results for the current round"""
        if not self.rounds:
            return
        
        current_round = self.rounds[-1]
        
        for game_idx, result in results.items():
            if game_idx < len(current_round):
                game = current_round[game_idx]
                game.result = result
                
                # Update player records
                white_player = self.players[game.white]
                
                if game.black == "BYE":
                    # Bye
                    white_player.score += 1
                    white_player.opponents.append('bye')
                    white_player.colors.append('bye')
                    white_player.had_pairing_bye = True
                else:
                    black_player = self.players[game.black]
                    
                    # Update scores
                    if result == "1-0":
                        white_player.score += 1
                    elif result == "0-1":
                        black_player.score += 1
                    elif result == "1/2-1/2":
                        white_player.score += 0.5
                        black_player.score += 0.5
                    
                    # Update opponents and colors
                    white_player.opponents.append(game.black)
                    white_player.colors.append('W')
                    
                    black_player.opponents.append(game.white)
                    black_player.colors.append('B')
    
    def update_player_stats(self):
        """Update Buchholz and sum of progressive scores"""
        # Calculate Buchholz (sum of opponents' scores)
        for player in self.players.values():
            buchholz = 0.0
            for opp_name in player.opponents:
                if opp_name != 'bye' and opp_name in self.players:
                    buchholz += self.players[opp_name].score
            player.buchholz = buchholz
        
        # Calculate sum of progressive scores
        for player in self.players.values():
            sum_points = 0.0
            cumulative = 0.0
            
            # Go through each round and accumulate points
            for round_games in self.rounds:
                round_score = 0.0
                
                # Find this player's game in this round
                for game in round_games:
                    if game.white == player.name:
                        if game.result == "1-0":
                            round_score = 1.0
                        elif game.result == "1/2-1/2":
                            round_score = 0.5
                        break
                    elif game.black == player.name:
                        if game.result == "0-1":
                            round_score = 1.0
                        elif game.result == "1/2-1/2":
                            round_score = 0.5
                        break
                
                cumulative += round_score
                sum_points += cumulative
            
            player.sum_points = sum_points
    
    def get_standings(self) -> List[Player]:
        """Get sorted standings"""
        standings = sorted(
            self.players.values(),
            key=lambda p: (-p.score, -p.buchholz, -p.sum_points, p.tpn)
        )
        return standings
    
    def edit_round_result(self, round_num: int, game_idx: int, new_result: str) -> bool:
        """Edit a result from a previous round and recalculate"""
        if round_num < 1 or round_num > len(self.rounds):
            return False
        
        round_games = self.rounds[round_num - 1]
        if game_idx >= len(round_games):
            return False
        
        # Update the result
        game = round_games[game_idx]
        game.result = new_result
        
        # Recalculate all stats from scratch
        self._recalculate_all_stats()
        
        return True
    
    def delete_rounds_from(self, from_round: int) -> bool:
        """Delete rounds from a specific round onwards"""
        if from_round < 1 or from_round > len(self.rounds):
            return False
        
        # Remove rounds
        self.rounds = self.rounds[:from_round - 1]
        self.current_round = from_round - 1
        
        # If no rounds left, tournament hasn't started
        if self.current_round == 0:
            self.tournament_started = False
        
        # Recalculate stats
        self._recalculate_all_stats()
        
        return True
    
    def _recalculate_all_stats(self):
        """Recalculate all player statistics from round history"""
        # Reset all player stats
        for player in self.players.values():
            player.score = 0.0
            player.opponents = []
            player.colors = []
            player.buchholz = 0.0
            player.sum_points = 0.0
            # player.floatingHistory = 0
            player.had_pairing_bye = False
            self._apply_late_entry_padding(player)
        
        # Replay all rounds
        for round_games in self.rounds:
            for game in round_games:
                if not game.result:
                    continue
                
                white_player = self.players[game.white]
                
                if game.black == "BYE":
                    white_player.score += 1
                    white_player.opponents.append('bye')
                    white_player.colors.append('bye')
                    white_player.had_pairing_bye = True
                else:
                    black_player = self.players[game.black]
                    
                    # Update scores
                    if game.result == "1-0":
                        white_player.score += 1
                    elif game.result == "0-1":
                        black_player.score += 1
                    elif game.result == "1/2-1/2":
                        white_player.score += 0.5
                        black_player.score += 0.5
                    
                    # Update opponents and colors
                    white_player.opponents.append(game.black)
                    white_player.colors.append('W')
                    
                    black_player.opponents.append(game.white)
                    black_player.colors.append('B')
        
        # Recalculate derived stats
        self.update_player_stats()

    def _assign_tpns_by_rating(self) -> None:
        """Number players by rating (desc), then name - the pairing engine's order.

        Active players come first and withdrawn ones after, so that the
        numbers equal what the engine computes for the players it pairs in
        round 1 (TournamentState.recalculateTPN over active players only).
        TPN parity matters for colour allocation (Art. 5.2.5).
        """
        def rating_order(p: Player):
            return (-p.rating, p.name)

        active = sorted([p for p in self.players.values() if not self.is_withdrawn(p.name)], key=rating_order)
        withdrawn = sorted([p for p in self.players.values() if self.is_withdrawn(p.name)], key=rating_order)
        for number, player in enumerate(active + withdrawn, start=1):
            player.tpn = number

    def _apply_late_entry_padding(self, player: Player):
        """Pad a late entrant's history for rounds they missed before joining,
        and mark them ineligible for a future pairing-allocated bye."""
        if player.late_entry_missed_rounds <= 0:
            return
        for _ in range(player.late_entry_missed_rounds):
            player.opponents.append('bye')
            player.colors.append('bye')
        player.had_pairing_bye = True
    
    def save_to_file(self, filename: str):
        """Save tournament to JSON file"""
        data = {
            'name': self.name,
            'total_rounds': self.total_rounds,
            'current_round': self.current_round,
            'created_date': self.created_date,
            'tournament_started': self.tournament_started,
            'withdrawn_players': list(self.withdrawn_players),
            'initial_color': self.initial_color,
            'players': {
                name: {
                    'name': p.name,
                    'sex': p.sex,
                    'rating': p.rating,
                    'score': p.score,
                    'buchholz': p.buchholz,
                    'sum_points': p.sum_points,
                    'opponents': p.opponents,
                    'colors': p.colors,
                    'tpn': p.tpn,
                    'had_pairing_bye': p.had_pairing_bye,
                    'had_forfeit_win': p.had_forfeit_win,
                    'late_entry_missed_rounds': p.late_entry_missed_rounds,
                }
                for name, p in self.players.items()
            },
            'rounds': [
                [
                    {
                        'white': game.white,
                        'black': game.black,
                        'result': game.result
                    }
                    for game in round_games
                ]
                for round_games in self.rounds
            ]
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    @classmethod
    def load_from_file(cls, filename: str, gui = None):
        """Load tournament from JSON file"""
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        tournament = cls(data['name'], data['total_rounds'], gui)
        tournament.current_round = data['current_round']
        tournament.created_date = data['created_date']
        tournament.tournament_started = data['tournament_started']
        tournament.withdrawn_players = set(data.get('withdrawn_players', []))
        tournament.initial_color = data.get('initial_color')
        
        # Load players
        for name, pdata in data['players'].items():
            player = Player(
                name=pdata['name'],
                rating=pdata['rating'],
                sex=pdata['sex'],
                score=pdata['score'],
                buchholz=pdata['buchholz'],
                sum_points=pdata['sum_points'],
                tpn=pdata.get('tpn', 0),
                opponents=pdata['opponents'],
                colors=pdata['colors'],
                had_pairing_bye=pdata.get('had_pairing_bye', False),
                had_forfeit_win=pdata.get('had_forfeit_win', False),
                late_entry_missed_rounds=pdata.get('late_entry_missed_rounds', 0),
            )
            tournament.players[name] = player
        
        # Load rounds
        for round_data in data['rounds']:
            round_games = []
            for game_data in round_data:
                game = Game(
                    white=game_data['white'],
                    black=game_data['black'],
                    result=game_data['result']
                )
                round_games.append(game)
            tournament.rounds.append(round_games)
        
        return tournament