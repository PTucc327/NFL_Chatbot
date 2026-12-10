"""
Tests for src/api_client.py

Loads the real module via importlib so it is never affected by mocks in other
test files. All HTTP calls are patched out with unittest.mock.
"""
import datetime
import json
import importlib.util
import os
import sys
import pytest
from unittest.mock import patch, MagicMock

# ─── Load the real modules directly ──────────────────────────────

def _load_module(name, rel_path):
    path = os.path.join(os.path.dirname(__file__), "..", rel_path)
    spec = importlib.util.spec_from_file_location(name, path)
    mod  = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

_utils_mod  = _load_module("_real_src_utils",  "src/utils.py")
_client_mod = _load_module("_real_src_api",    "src/api_client.py")

# Convenience references
get_player_profile_smart = _client_mod.get_player_profile_smart
get_player_injury        = _client_mod.get_player_injury
get_fantasy_player_stats = _client_mod.get_fantasy_player_stats
get_player_comparison    = _client_mod.get_player_comparison
get_trade_analysis       = _client_mod.get_trade_analysis
_build_lookup            = _client_mod._build_lookup


# ─── Shared fake data ─────────────────────────────────────────────

FAKE_PLAYERS = {
    "4984": {
        "player_id": "4984", "full_name": "Josh Allen", "first_name": "Josh",
        "last_name": "Allen", "position": "QB", "team": "BUF", "active": True,
        "years_exp": 8, "injury_status": None, "injury_body_part": None,
        "injury_notes": None, "practice_participation": None,
        "depth_chart_position": "QB", "depth_chart_order": 1,
    },
    "2212": {
        "player_id": "2212", "full_name": "Josh Allen", "first_name": "Josh",
        "last_name": "Allen", "position": "G", "team": None, "active": False,
        "years_exp": 3, "injury_status": None, "injury_body_part": None,
        "injury_notes": None, "practice_participation": None,
        "depth_chart_position": None, "depth_chart_order": None,
    },
    "6794": {
        "player_id": "6794", "full_name": "Patrick Mahomes", "first_name": "Patrick",
        "last_name": "Mahomes", "position": "QB", "team": "KC", "active": True,
        "years_exp": 9, "injury_status": "Questionable", "injury_body_part": "Ankle",
        "injury_notes": "Day-to-day", "practice_participation": "Limited",
        "depth_chart_position": "QB", "depth_chart_order": 1,
    },
}

FAKE_STATS = {
    "4984": {"pts_ppr": 312.5},
    "6794": {"pts_ppr": 298.0},
}


@pytest.fixture(autouse=True)
def inject_cache():
    """Put fake player data in the module's cache before each test."""
    _client_mod._PLAYER_CACHE      = FAKE_PLAYERS
    _client_mod._PLAYER_CACHE_LAST = datetime.datetime.now().timestamp() + 9999
    # Stats/week caches would otherwise carry one test's mocked data into the next.
    _client_mod._STATS_CACHE.clear()
    _client_mod._WEEK_CACHE.update(week=None, at=0.0)
    yield
    _client_mod._PLAYER_CACHE      = {}
    _client_mod._PLAYER_CACHE_LAST = 0
    _client_mod._STATS_CACHE.clear()


# ─── _current_nfl_season_year ─────────────────────────────────────

class TestCurrentNflSeasonYear:
    def test_offseason_returns_previous_year(self):
        # Patch datetime.datetime.now inside the real api_client module
        fake_now = datetime.datetime(2026, 7, 1)
        with patch.object(_client_mod.datetime, "datetime",
                          wraps=datetime.datetime) as mock_dt:
            mock_dt.now.return_value = fake_now
            result = _client_mod._current_nfl_season_year()
        assert result == 2025

    def test_in_season_returns_current_year(self):
        fake_now = datetime.datetime(2025, 10, 15)
        with patch.object(_client_mod.datetime, "datetime",
                          wraps=datetime.datetime) as mock_dt:
            mock_dt.now.return_value = fake_now
            result = _client_mod._current_nfl_season_year()
        assert result == 2025


# ─── get_player_profile_smart ─────────────────────────────────────

class TestGetPlayerProfileSmart:
    def test_active_josh_allen_returned(self):
        with patch.object(_client_mod, "get_fantasy_player_stats", return_value="312 PPR pts"):
            result = get_player_profile_smart("josh allen")
        assert isinstance(result, str)
        assert "Josh Allen" in result
        assert "BUF" in result

    def test_profile_contains_position(self):
        with patch.object(_client_mod, "get_fantasy_player_stats", return_value="312 PPR pts"):
            result = get_player_profile_smart("josh allen")
        assert "QB" in result

    def test_profile_shows_depth_chart(self):
        with patch.object(_client_mod, "get_fantasy_player_stats", return_value="312 PPR pts"):
            result = get_player_profile_smart("josh allen")
        assert "Starter" in result

    def test_injured_player_shows_status(self):
        with patch.object(_client_mod, "get_fantasy_player_stats", return_value="298 PPR pts"):
            result = get_player_profile_smart("patrick mahomes")
        assert "Questionable" in result

    def test_unknown_player_not_found(self):
        result = get_player_profile_smart("zxcvbnm qwerty")
        assert isinstance(result, str)
        assert "couldn't find" in result.lower()

    def test_legend_returns_legend_card(self):
        _client_mod._LEGENDS = _build_lookup([{
            "name": "Tom Brady", "status": "Retired (HOF 2028)",
            "teams": "Patriots, Buccaneers", "stats": "89,214 Yds", "awards": "7x SB Champ",
        }])
        result = get_player_profile_smart("tom brady")
        assert "Legend" in result
        assert "HOF" in result
        _client_mod._LEGENDS = {}  # clean up


# ─── get_player_injury ────────────────────────────────────────────

class TestGetPlayerInjury:
    def test_healthy_player_shows_healthy(self):
        result = get_player_injury("josh allen")
        assert "Josh Allen" in result
        assert "Healthy" in result

    def test_injured_player_shows_status(self):
        result = get_player_injury("patrick mahomes")
        assert "Questionable" in result

    def test_injured_player_shows_body_part(self):
        result = get_player_injury("patrick mahomes")
        assert "Ankle" in result

    def test_injured_player_shows_practice(self):
        result = get_player_injury("patrick mahomes")
        assert "Limited" in result

    def test_shows_depth_chart(self):
        result = get_player_injury("patrick mahomes")
        assert "Starter" in result or "Depth Chart" in result

    def test_unknown_player(self):
        result = get_player_injury("nobody special here")
        assert "couldn't find" in result.lower()


# ─── get_fantasy_player_stats ─────────────────────────────────────

class TestGetFantasyPlayerStats:
    def test_known_player_returns_points(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_STATS):
            result = get_fantasy_player_stats("josh allen")
        assert "312" in result
        assert "PPR" in result

    def test_unknown_player_returns_not_found(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_STATS):
            result = get_fantasy_player_stats("zxcvbnm nobody")
        assert "not seeing" in result.lower() or "no" in result.lower()


# ─── get_player_comparison ────────────────────────────────────────

class TestGetPlayerComparison:
    def test_both_players_in_output(self):
        with patch.object(_client_mod, "get_player_weekly_stats", return_value="Wk 17: 30 pts"), \
             patch.object(_client_mod, "get_fantasy_player_stats", return_value="pts"):
            result = get_player_comparison("josh allen", "patrick mahomes")
        assert "Josh Allen" in result
        assert "Patrick Mahomes" in result

    def test_output_has_player_sections(self):
        with patch.object(_client_mod, "get_player_weekly_stats", return_value="stats"), \
             patch.object(_client_mod, "get_fantasy_player_stats", return_value="pts"):
            result = get_player_comparison("josh allen", "patrick mahomes")
        assert "PLAYER 1" in result
        assert "PLAYER 2" in result


# ─── get_trade_analysis ───────────────────────────────────────────

class TestGetTradeAnalysis:
    def test_both_players_in_output(self):
        with patch.object(_client_mod, "get_player_weekly_stats", return_value="stats"), \
             patch.object(_client_mod, "get_fantasy_player_stats", return_value="pts"), \
             patch.object(_client_mod, "get_next_game", return_value="Bills vs Chiefs"):
            result = get_trade_analysis("josh allen", "patrick mahomes")
        assert "Josh Allen" in result
        assert "Patrick Mahomes" in result

    def test_output_has_give_receive_sections(self):
        with patch.object(_client_mod, "get_player_weekly_stats", return_value="stats"), \
             patch.object(_client_mod, "get_fantasy_player_stats", return_value="pts"), \
             patch.object(_client_mod, "get_next_game", return_value="game"):
            result = get_trade_analysis("josh allen", "patrick mahomes")
        assert "GIVING AWAY" in result
        assert "RECEIVING" in result


# ─── get_waiver_recommendations ──────────────────────────────────

# Fake free-agent players (no team assigned)
FAKE_FREE_AGENTS = {
    "fa_001": {
        "player_id": "fa_001", "full_name": "DeAndre Hopkins",
        "position": "WR", "team": None, "active": True,
        "injury_status": None, "injury_body_part": None,
    },
    "fa_002": {
        "player_id": "fa_002", "full_name": "Odell Beckham Jr",
        "position": "WR", "team": None, "active": True,
        "injury_status": "Questionable", "injury_body_part": "Hamstring",
    },
    "fa_003": {
        "player_id": "fa_003", "full_name": "Cam Akers",
        "position": "RB", "team": None, "active": True,
        "injury_status": None, "injury_body_part": None,
    },
}

FAKE_WEEK_STATS = {
    "fa_001": {"pts_ppr": 18.4},
    "fa_002": {"pts_ppr": 12.1},
    "fa_003": {"pts_ppr": 9.7},
}


FAKE_TRENDING = [
    {"player_id": "fa_002", "count": 900},
    {"player_id": "fa_001", "count": 500},
    {"player_id": "fa_003", "count": 300},
    {"player_id": "unknown_id", "count": 100},
]


def _waiver_fetch(url, params=None, headers=None):
    """Routes the trending-adds call and weekly-stats calls to fake data."""
    return FAKE_TRENDING if "trending" in url else FAKE_WEEK_STATS


class TestGetWaiverRecommendations:
    @pytest.fixture(autouse=True)
    def inject_fa_cache(self):
        _client_mod._PLAYER_CACHE      = FAKE_FREE_AGENTS
        _client_mod._PLAYER_CACHE_LAST = datetime.datetime.now().timestamp() + 9999
        yield
        _client_mod._PLAYER_CACHE      = {}
        _client_mod._PLAYER_CACHE_LAST = 0

    def test_returns_trending_players(self):
        with patch.object(_client_mod, "fetch_json", side_effect=_waiver_fetch):
            result = _client_mod.get_waiver_recommendations()
        assert "DeAndre Hopkins" in result

    def test_ranked_by_add_count(self):
        with patch.object(_client_mod, "fetch_json", side_effect=_waiver_fetch):
            result = _client_mod.get_waiver_recommendations()
        assert result.index("Odell Beckham Jr") < result.index("DeAndre Hopkins")
        assert "900" in result

    def test_position_filter_wr(self):
        with patch.object(_client_mod, "fetch_json", side_effect=_waiver_fetch):
            result = _client_mod.get_waiver_recommendations(position="WR")
        assert "WR" in result
        # RB should not appear in a WR-only query
        assert "Cam Akers" not in result

    def test_injured_player_flagged(self):
        with patch.object(_client_mod, "fetch_json", side_effect=_waiver_fetch):
            result = _client_mod.get_waiver_recommendations()
        assert "Questionable" in result

    def test_invalid_position_returns_message(self):
        result = _client_mod.get_waiver_recommendations(position="QB1")
        assert "recognised" in result.lower() or "not" in result.lower()

    def test_trending_feed_error_returns_message(self):
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "timeout"}):
            result = _client_mod.get_waiver_recommendations()
        assert "couldn't reach" in result

    def test_output_has_ranking_header(self):
        with patch.object(_client_mod, "fetch_json", side_effect=_waiver_fetch):
            result = _client_mod.get_waiver_recommendations()
        assert "Waiver Wire" in result


# ─── Shared ESPN-shaped payloads ──────────────────────────────────

def _make_event(away_name, home_name, away_score, home_score,
                state="post", detail="Final", date="2025-09-07T20:00:00Z",
                venue="Highmark Stadium", odds=None):
    """Builds a minimal ESPN scoreboard event dict."""
    comp = {
        "competitors": [
            {"homeAway": "away", "team": {"displayName": away_name}, "score": away_score},
            {"homeAway": "home", "team": {"displayName": home_name}, "score": home_score},
        ],
        "status": {"type": {"state": state, "shortDetail": detail}},
        "venue": {"fullName": venue},
    }
    if odds:
        comp["odds"] = odds
    return {"date": date, "competitions": [comp]}


FAKE_SCOREBOARD = {
    "events": [
        _make_event("Buffalo Bills", "New England Patriots", "24", "17",
                    state="post", detail="Final"),
        _make_event("Kansas City Chiefs", "Los Angeles Chargers", "28", "21",
                    state="in", detail="3rd Qtr"),
        _make_event("Dallas Cowboys", "Philadelphia Eagles", "0", "0",
                    state="pre", detail="8:20 PM ET",
                    date="2099-09-14T00:20:00Z"),   # far future for "pre"
    ]
}

FAKE_STANDINGS = {
    "children": [
        {
            "name": "AFC",
            "standings": {
                "entries": [
                    {
                        "team": {"displayName": "Buffalo Bills"},
                        "stats": [
                            {"name": "wins",   "displayValue": "13"},
                            {"name": "losses", "displayValue": "4"},
                            {"name": "ties",   "displayValue": "0"},
                        ],
                    },
                    {
                        "team": {"displayName": "Kansas City Chiefs"},
                        "stats": [
                            {"name": "wins",   "displayValue": "14"},
                            {"name": "losses", "displayValue": "3"},
                            {"name": "ties",   "displayValue": "0"},
                        ],
                    },
                ]
            },
        }
    ]
}

FAKE_SCHEDULE = {
    "events": [
        # Past game
        {
            "date": "2025-09-07T20:00:00Z",
            "competitions": [{
                "competitors": [
                    {"homeAway": "away", "team": {"displayName": "Buffalo Bills"},
                     "score": {"displayValue": "24"}},
                    {"homeAway": "home", "team": {"displayName": "New England Patriots"},
                     "score": {"displayValue": "17"}},
                ],
                "status": {"type": {"state": "post", "shortDetail": "Final"}},
            }],
        },
        # Future game
        {
            "date": "2099-09-14T20:00:00Z",
            "competitions": [{
                "competitors": [
                    {"homeAway": "away", "team": {"displayName": "Buffalo Bills"},
                     "score": {"displayValue": "0"}},
                    {"homeAway": "home", "team": {"displayName": "Kansas City Chiefs"},
                     "score": {"displayValue": "0"}},
                ],
                "status": {"type": {"state": "pre", "shortDetail": "8:20 PM ET"}},
            }],
        },
    ]
}

FAKE_TEAM_META = {
    "id": "2",
    "displayName": "Buffalo Bills",
    "abbr": "buf",
    "slug": "buffalo-bills",
    "schedule_url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/2/schedule",
}


# ─── get_live_scores ──────────────────────────────────────────────

class TestGetLiveScores:
    def test_returns_scoreboard_header(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_SCOREBOARD):
            result = _client_mod.get_live_scores()
        assert "NFL Scoreboard" in result

    def test_shows_final_game(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_SCOREBOARD):
            result = _client_mod.get_live_scores()
        assert "Bills" in result or "Buffalo" in result

    def test_shows_live_game(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_SCOREBOARD):
            result = _client_mod.get_live_scores()
        assert "Live Right Now" in result or "3rd Qtr" in result

    def test_team_filter_returns_only_that_team(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_SCOREBOARD):
            result = _client_mod.get_live_scores("Buffalo Bills")
        # Bills appear
        assert "Bills" in result or "Buffalo" in result
        # Chiefs-Chargers game should be excluded
        assert "Kansas City" not in result

    def test_api_error_returns_friendly_message(self):
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "timeout"}):
            result = _client_mod.get_live_scores()
        assert "trouble" in result.lower() or "error" in result.lower()

    def test_empty_events_returns_no_games_message(self):
        with patch.object(_client_mod, "fetch_json", return_value={"events": []}):
            result = _client_mod.get_live_scores()
        assert "right now" in result.lower() or "schedule" in result.lower()


# ─── get_standings ────────────────────────────────────────────────

class TestGetStandings:
    def test_returns_standings_header(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_STANDINGS), \
             patch.object(_client_mod, "find_team", return_value=None):
            result = _client_mod.get_standings()
        assert "Standings" in result

    def test_contains_team_records(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_STANDINGS), \
             patch.object(_client_mod, "find_team", return_value=None):
            result = _client_mod.get_standings()
        assert "13-4" in result or "14-3" in result

    def test_team_specific_query(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_STANDINGS), \
             patch.object(_client_mod, "find_team", return_value=FAKE_TEAM_META):
            result = _client_mod.get_standings("Buffalo Bills")
        assert "Buffalo Bills" in result
        assert "13-4" in result

    def test_unknown_team_returns_not_found(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_STANDINGS), \
             patch.object(_client_mod, "find_team", return_value={"displayName": "Fake Team FC"}):
            result = _client_mod.get_standings("Fake Team FC")
        assert "couldn't find" in result.lower()

    def test_api_error_returns_friendly_message(self):
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "timeout"}):
            result = _client_mod.get_standings()
        assert "trouble" in result.lower() or "⚠️" in result


# ─── get_next_game & get_last_game ────────────────────────────────

class TestGetNextGame:
    def test_returns_opponent_name(self):
        with patch.object(_client_mod, "find_team", return_value=FAKE_TEAM_META), \
             patch.object(_client_mod, "fetch_json", return_value=FAKE_SCHEDULE):
            result = _client_mod.get_next_game("Buffalo Bills")
        assert "Kansas City" in result or "Chiefs" in result

    def test_returns_date_string(self):
        with patch.object(_client_mod, "find_team", return_value=FAKE_TEAM_META), \
             patch.object(_client_mod, "fetch_json", return_value=FAKE_SCHEDULE):
            result = _client_mod.get_next_game("Buffalo Bills")
        # Should contain a year or day-of-week or time
        assert any(x in result for x in ["ET", "2099", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"])

    def test_unknown_team_returns_not_found(self):
        with patch.object(_client_mod, "find_team", return_value=None):
            result = _client_mod.get_next_game("Fake Team")
        assert "couldn't" in result.lower() or "find" in result.lower()

    def test_no_future_games_returns_message(self):
        schedule_no_future = {"events": [FAKE_SCHEDULE["events"][0]]}  # only past game
        with patch.object(_client_mod, "find_team", return_value=FAKE_TEAM_META), \
             patch.object(_client_mod, "fetch_json", return_value=schedule_no_future):
            result = _client_mod.get_next_game("Buffalo Bills")
        assert "don't have" in result.lower() or "lined up" in result.lower()


class TestGetLastGame:
    def test_returns_score(self):
        with patch.object(_client_mod, "find_team", return_value=FAKE_TEAM_META), \
             patch.object(_client_mod, "fetch_json", return_value=FAKE_SCHEDULE):
            result = _client_mod.get_last_game("Buffalo Bills")
        assert "24" in result or "17" in result

    def test_returns_both_team_names(self):
        with patch.object(_client_mod, "find_team", return_value=FAKE_TEAM_META), \
             patch.object(_client_mod, "fetch_json", return_value=FAKE_SCHEDULE):
            result = _client_mod.get_last_game("Buffalo Bills")
        assert "Buffalo Bills" in result or "Bills" in result

    def test_unknown_team_returns_not_found(self):
        with patch.object(_client_mod, "find_team", return_value=None):
            result = _client_mod.get_last_game("Fake Team")
        assert "not finding" in result.lower() or "find" in result.lower()

    def test_no_past_games_returns_message(self):
        schedule_no_past = {"events": [FAKE_SCHEDULE["events"][1]]}  # only future game
        with patch.object(_client_mod, "find_team", return_value=FAKE_TEAM_META), \
             patch.object(_client_mod, "fetch_json", return_value=schedule_no_past):
            result = _client_mod.get_last_game("Buffalo Bills")
        assert "can't" in result.lower() or "find" in result.lower()


# ─── get_team_news & get_league_headlines ─────────────────────────

FAKE_ARTICLES = [
    {"title": "Bills sign top free agent wide receiver", "link": "https://example.com/1", "desc": "Buffalo Bills news"},
    {"title": "NFL Week 1 preview", "link": "https://example.com/2", "desc": "Around the NFL"},
]


class TestGetTeamNews:
    def test_no_team_name_returns_prompt(self):
        result = _client_mod.get_team_news("")
        assert "which team" in result.lower() or "love" in result.lower()

    def test_returns_headline_when_articles_found(self):
        with patch.object(_client_mod, "_fetch_rss_thread", return_value=FAKE_ARTICLES):
            result = _client_mod.get_team_news("Buffalo Bills")
        assert "Bills" in result or "buffalo" in result.lower() or "wide receiver" in result.lower()

    def test_quiet_message_when_no_articles_match(self):
        with patch.object(_client_mod, "_fetch_rss_thread", return_value=[]):
            result = _client_mod.get_team_news("Buffalo Bills")
        assert "quiet" in result.lower() or "couldn't" in result.lower() or "moment" in result.lower()

    def test_output_contains_markdown_link(self):
        with patch.object(_client_mod, "_fetch_rss_thread", return_value=FAKE_ARTICLES):
            result = _client_mod.get_team_news("Buffalo Bills")
        # Result should have at least one markdown link [text](url)
        assert "http" in result or "example.com" in result or "📰" in result


class TestGetLeagueHeadlines:
    def test_returns_header(self):
        with patch.object(_client_mod, "_fetch_rss_thread", return_value=FAKE_ARTICLES):
            result = _client_mod.get_league_headlines()
        assert "NFL" in result or "Around" in result or "league" in result.lower()

    def test_no_articles_returns_fallback(self):
        with patch.object(_client_mod, "_fetch_rss_thread", return_value=[]):
            result = _client_mod.get_league_headlines()
        assert "couldn't" in result.lower() or "try again" in result.lower()

    def test_deduplication_removes_duplicates(self):
        # If both RSS sources return the same headline, it should appear once
        dupe_articles = FAKE_ARTICLES + FAKE_ARTICLES  # exact duplicates
        with patch.object(_client_mod, "_fetch_rss_thread", return_value=dupe_articles):
            result = _client_mod.get_league_headlines(limit=10)
        # Should only appear once even though the source returned it twice
        assert result.count("Bills sign top free agent") == 1


# ─── get_player_weekly_stats ──────────────────────────────────────

FAKE_WEEKLY_DATA = {
    "4984": {
        "pts_ppr": 28.5,
        "pass_yd": 312, "pass_td": 3, "pass_int": 0, "rush_yd": 42,
    }
}

FAKE_WEEKLY_DATA_RB = {
    "rb_001": {
        "pts_ppr": 22.1,
        "rush_yd": 110, "rush_td": 1, "rec": 4, "rec_yd": 35,
    }
}


class TestGetPlayerWeeklyStats:
    def test_qb_stats_line_format(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_WEEKLY_DATA):
            result = _client_mod.get_player_weekly_stats("josh allen", num_weeks=1)
        assert "Pass" in result
        assert "312" in result

    def test_unknown_player_returns_not_found(self):
        result = _client_mod.get_player_weekly_stats("zxcvbnm nobody", num_weeks=1)
        assert "no weekly stats" in result.lower() or "not found" in result.lower()

    def test_no_stats_in_cache_returns_no_data_message(self):
        # fetch_json returns empty dict — no stats for the player this week
        with patch.object(_client_mod, "fetch_json", return_value={}):
            result = _client_mod.get_player_weekly_stats("josh allen", num_weeks=1)
        assert "no weekly stats" in result.lower() or "available" in result.lower()

    def test_rb_stats_line_format(self):
        rb_player = {
            "rb_001": {
                "player_id": "rb_001", "full_name": "Derrick Henry",
                "position": "RB", "team": "BAL", "active": True,
                "injury_status": None, "injury_body_part": None,
                "depth_chart_position": "RB", "depth_chart_order": 1,
            }
        }
        _client_mod._PLAYER_CACHE = rb_player
        _client_mod._PLAYER_CACHE_LAST = datetime.datetime.now().timestamp() + 9999
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_WEEKLY_DATA_RB):
            result = _client_mod.get_player_weekly_stats("derrick henry", num_weeks=1)
        assert "Rush" in result or "Rec" in result
        # Restore
        _client_mod._PLAYER_CACHE = FAKE_PLAYERS
        _client_mod._PLAYER_CACHE_LAST = datetime.datetime.now().timestamp() + 9999


# ─── get_fantasy_sit_start ────────────────────────────────────────

class TestGetFantasySitStart:
    def test_returns_player_name_and_position(self):
        with patch.object(_client_mod, "get_player_weekly_stats", return_value="Wk 5: 28 pts"), \
             patch.object(_client_mod, "get_player_injury", return_value="Healthy"), \
             patch.object(_client_mod, "get_next_game", return_value="vs Chiefs Sunday"):
            result = _client_mod.get_fantasy_sit_start("josh allen")
        assert "Josh Allen" in result
        assert "QB" in result

    def test_returns_injury_block(self):
        with patch.object(_client_mod, "get_player_weekly_stats", return_value="Wk 5: 28 pts"), \
             patch.object(_client_mod, "get_player_injury", return_value="🏥 Josh Allen — Healthy") as mock_inj, \
             patch.object(_client_mod, "get_next_game", return_value="vs Chiefs"):
            result = _client_mod.get_fantasy_sit_start("josh allen")
        mock_inj.assert_called()
        assert "Healthy" in result or "🏥" in result

    def test_returns_matchup_block(self):
        with patch.object(_client_mod, "get_player_weekly_stats", return_value="Wk 5: 28 pts"), \
             patch.object(_client_mod, "get_player_injury", return_value="Healthy"), \
             patch.object(_client_mod, "get_next_game", return_value="vs Kansas City Chiefs Sunday") as mock_next:
            result = _client_mod.get_fantasy_sit_start("josh allen")
        mock_next.assert_called()
        assert "Upcoming Matchup" in result

    def test_opponent_context_included_when_provided(self):
        with patch.object(_client_mod, "get_player_weekly_stats", return_value="stats"), \
             patch.object(_client_mod, "get_player_injury", return_value="Healthy"), \
             patch.object(_client_mod, "get_next_game", return_value="next game"):
            result = _client_mod.get_fantasy_sit_start("josh allen", opponent_team="Kansas City Chiefs")
        assert "Kansas City Chiefs" in result

    def test_unknown_player_returns_not_found(self):
        result = _client_mod.get_fantasy_sit_start("zxcvbnm nobody")
        assert "couldn't find" in result.lower()


# ─── get_game_odds ────────────────────────────────────────────────

FAKE_SCOREBOARD_WITH_ODDS = {
    "events": [
        _make_event(
            "Buffalo Bills", "Kansas City Chiefs", "0", "0",
            state="pre", detail="8:20 PM ET",
            date="2099-09-14T00:20:00Z",
            odds=[{"details": "Bills -6.5", "overUnder": 47.5}],
        )
    ]
}


class TestGetGameOdds:
    def test_returns_spread_and_over_under(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_SCOREBOARD_WITH_ODDS):
            result = _client_mod.get_game_odds("Buffalo Bills")
        assert "-6.5" in result
        assert "47.5" in result

    def test_game_without_odds_returns_not_available_message(self):
        scoreboard_no_odds = {
            "events": [_make_event("Buffalo Bills", "New England Patriots", "0", "0")]
        }
        with patch.object(_client_mod, "fetch_json", return_value=scoreboard_no_odds):
            result = _client_mod.get_game_odds("Buffalo Bills")
        assert "aren't out" in result.lower() or "not" in result.lower()

    def test_team_not_playing_returns_no_lines_message(self):
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_SCOREBOARD_WITH_ODDS):
            result = _client_mod.get_game_odds("Green Bay Packers")
        assert "couldn't find" in result.lower() or "active" in result.lower()

    def test_api_error_returns_friendly_message(self):
        # This is the bug that was fixed — previously crashed on __error key
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "timeout"}):
            result = _client_mod.get_game_odds("Buffalo Bills")
        assert "trouble" in result.lower() or "try again" in result.lower()


# ─── ensure_team_cache & detect_team_from_query ───────────────────

FAKE_TEAMS_RESPONSE = {
    "sports": [{
        "leagues": [{
            "teams": [
                {"team": {"id": "2", "displayName": "Buffalo Bills",
                          "abbreviation": "BUF", "slug": "buffalo-bills"}},
                {"team": {"id": "6", "displayName": "New York Giants",
                          "abbreviation": "NYG", "slug": "new-york-giants"}},
            ]
        }]
    }]
}


class TestEnsureTeamCache:
    def test_cache_populated_after_call(self):
        _client_mod._TEAM_CACHE      = {}
        _client_mod._TEAM_CACHE_LAST = 0
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_TEAMS_RESPONSE):
            _client_mod.ensure_team_cache()
        assert "buffalo bills" in _client_mod._TEAM_CACHE
        assert "buf" in _client_mod._TEAM_CACHE

    def test_stale_cache_is_not_refetched(self):
        # Prime cache with a valid TTL
        _client_mod._TEAM_CACHE      = {"buffalo bills": FAKE_TEAM_META}
        _client_mod._TEAM_CACHE_LAST = datetime.datetime.now().timestamp() + 9999
        with patch.object(_client_mod, "fetch_json") as mock_fetch:
            _client_mod.ensure_team_cache()
            mock_fetch.assert_not_called()

    def test_api_error_leaves_cache_empty(self):
        _client_mod._TEAM_CACHE      = {}
        _client_mod._TEAM_CACHE_LAST = 0
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "network error"}):
            _client_mod.ensure_team_cache()
        assert _client_mod._TEAM_CACHE == {}


class TestDetectTeamFromQuery:
    def test_detects_full_name(self):
        _client_mod._TEAM_CACHE      = {}
        _client_mod._TEAM_CACHE_LAST = 0
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_TEAMS_RESPONSE):
            result = _client_mod.detect_team_from_query("How did the Buffalo Bills do?")
        assert result == "Buffalo Bills"

    def test_detects_nickname(self):
        # "pats" → "patriots" via NICKNAMES dict
        result = _client_mod.detect_team_from_query("How are the pats doing?")
        assert result == "patriots"

    def test_returns_none_for_unknown_team(self):
        _client_mod._TEAM_CACHE      = {}
        _client_mod._TEAM_CACHE_LAST = 0
        with patch.object(_client_mod, "fetch_json", return_value=FAKE_TEAMS_RESPONSE):
            result = _client_mod.detect_team_from_query("Who won the basketball game?")
        assert result is None


# ─── Team-qualified player lookup (same-name disambiguation) ──────

def _team_meta(team_id, name, abbr):
    return {"id": team_id, "displayName": name, "abbr": abbr, "slug": "",
            "schedule_url": ""}


_JEFFERSON_TEAMS = {}
for _m in (_team_meta("16", "Minnesota Vikings", "min"),
           _team_meta("5", "Cleveland Browns", "cle"),
           _team_meta("28", "Washington Commanders", "wsh")):
    _JEFFERSON_TEAMS[_m["displayName"].lower()] = _m
    _JEFFERSON_TEAMS[_m["abbr"]] = _m
    _JEFFERSON_TEAMS[_m["id"]] = _m

_JEFFERSONS = {
    "6794x": {"player_id": "6794x", "full_name": "Justin Jefferson", "position": "WR",
              "team": "MIN", "active": True, "years_exp": 6, "search_rank": 12},
    "9001": {"player_id": "9001", "full_name": "Justin Jefferson", "position": "LB",
             "team": "CLE", "active": True, "years_exp": 2, "search_rank": 9999999},
    "9002": {"player_id": "9002", "full_name": "Justin Jefferson", "position": "S",
             "team": None, "active": True, "years_exp": 1},
}


class TestTeamQualifiedProfile:
    @pytest.fixture(autouse=True)
    def jefferson_caches(self):
        _client_mod._PLAYER_CACHE = _JEFFERSONS
        _client_mod._TEAM_CACHE = _JEFFERSON_TEAMS
        _client_mod._TEAM_CACHE_LAST = datetime.datetime.now().timestamp() + 9999
        yield
        _client_mod._TEAM_CACHE = {}
        _client_mod._TEAM_CACHE_LAST = 0

    def test_same_name_without_team_asks_which_one(self):
        result = get_player_profile_smart("justin jefferson")
        assert isinstance(result, dict) and result["type"] == "selection_required"
        # The two rostered players; the unsigned free agent is dropped.
        assert len(result["matches"]) == 2

    def test_team_argument_selects_one_player(self):
        with patch.object(_client_mod, "get_fantasy_player_stats", return_value="0 pts"):
            result = get_player_profile_smart("justin jefferson", team="Minnesota Vikings")
        assert isinstance(result, str)
        assert "MIN" in result and "WR" in result

    def test_free_agent_does_not_survive_team_filter(self):
        # Regression: "" in "CLEVELAND BROWNS" was True, so free agents always matched.
        with patch.object(_client_mod, "get_fantasy_player_stats", return_value="0 pts"):
            result = get_player_profile_smart("justin jefferson", team="browns")
        assert isinstance(result, str)
        assert "CLE" in result and "LB" in result

    def test_sleeper_abbr_maps_washington(self):
        assert _client_mod.sleeper_team_abbr("Washington Commanders") == "WAS"
        assert _client_mod.sleeper_team_abbr("WAS") == "WAS"
        assert _client_mod.sleeper_team_abbr("vikings") == "MIN"
        assert _client_mod.sleeper_team_abbr(None) is None

    def test_resolver_prefers_most_prominent_same_name_player(self):
        # Regression: the LB's stats were shown on the Vikings WR's profile.
        pid, p = _client_mod._resolve_player("Justin Jefferson")
        assert p["team"] == "MIN" and p["position"] == "WR"

    def test_season_stats_use_resolved_player(self):
        stats = {"6794x": {"pts_ppr": 201.4}, "9001": {"pts_ppr": 0}}
        with patch.object(_client_mod, "fetch_json", return_value=stats):
            assert "201.4" in get_fantasy_player_stats("Justin Jefferson")
            assert "0 PPR" in get_fantasy_player_stats("Justin Jefferson", team="CLE")

    def test_season_stats_network_error_is_not_zero_points(self):
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "timeout"}):
            result = get_fantasy_player_stats("Justin Jefferson")
        assert "couldn't reach" in result


# ─── _current_nfl_week ────────────────────────────────────────────

class TestCurrentNflWeek:
    @pytest.fixture(autouse=True)
    def clear_week_cache(self):
        _client_mod._WEEK_CACHE.update(week=None, at=0.0)
        yield
        _client_mod._WEEK_CACHE.update(week=None, at=0.0)

    def test_uses_sleeper_state(self):
        state = {"week": 5, "season_type": "regular", "season": "2026"}
        with patch.object(_client_mod, "fetch_json", return_value=state):
            assert _client_mod._current_nfl_week() == 5

    def test_falls_back_to_calendar_on_error(self):
        # 2026: Labor Day Sep 7, so the Tuesday after Week 4 (Oct 6) is Week 5.
        class FakeDate(datetime.date):
            @classmethod
            def today(cls):
                return cls(2026, 10, 6)
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "x"}), \
             patch.object(_client_mod, "_current_nfl_season_year", return_value=2026), \
             patch.object(_client_mod.datetime, "date", FakeDate):
            assert _client_mod._current_nfl_week() == 5

    def test_result_is_cached(self):
        state = {"week": 7, "season_type": "regular"}
        with patch.object(_client_mod, "fetch_json", return_value=state) as mock_fetch:
            _client_mod._current_nfl_week()
            _client_mod._current_nfl_week()
        assert mock_fetch.call_count == 1


# ─── Stats cache ──────────────────────────────────────────────────

class TestStatsCache:
    RAW = {"4984": {"pts_ppr": 30.5, "pass_yd": 280, "gp": 1, "off_snp": 70}}

    def test_trims_to_used_fields(self):
        with patch.object(_client_mod, "fetch_json", return_value=self.RAW), \
             patch.object(_client_mod, "_current_nfl_week", return_value=5):
            data = _client_mod._get_stats(2026, 3)
        assert data == {"4984": {"pts_ppr": 30.5, "pass_yd": 280, "gp": 1}}

    def test_second_call_is_cached(self):
        with patch.object(_client_mod, "fetch_json", return_value=self.RAW) as mock_fetch, \
             patch.object(_client_mod, "_current_nfl_week", return_value=5):
            _client_mod._get_stats(2026, 3)
            _client_mod._get_stats(2026, 3)
        assert mock_fetch.call_count == 1

    def test_errors_are_not_cached(self):
        with patch.object(_client_mod, "fetch_json",
                          side_effect=[{"__error": "timeout"}, self.RAW]), \
             patch.object(_client_mod, "_current_nfl_week", return_value=5):
            assert _client_mod._get_stats(2026, 3) is None
            assert _client_mod._get_stats(2026, 3) is not None

    def test_live_week_expires_sooner_than_final_week(self):
        with patch.object(_client_mod, "fetch_json", return_value=self.RAW) as mock_fetch, \
             patch.object(_client_mod, "_current_nfl_week", return_value=5), \
             patch.object(_client_mod, "_current_nfl_season_year", return_value=2026):
            _client_mod._get_stats(2026, 3)   # final week
            _client_mod._get_stats(2026, 5)   # in-progress week
            # Age both entries past the live TTL but within the final TTL.
            for key, (at, data) in list(_client_mod._STATS_CACHE.items()):
                _client_mod._STATS_CACHE[key] = (at - _client_mod._LIVE_STATS_TTL - 1, data)
            _client_mod._get_stats(2026, 3)
            _client_mod._get_stats(2026, 5)
        assert mock_fetch.call_count == 3  # only week 5 was re-fetched


# ─── Box scores ───────────────────────────────────────────────────

_BOX_TEAMS = {}
for _m in (_team_meta("19", "New York Giants", "nyg"), _team_meta("22", "Arizona Cardinals", "ari"),
           _team_meta("12", "Kansas City Chiefs", "kc")):
    _m["schedule_url"] = f"sched/{_m['id']}"
    _BOX_TEAMS[_m["displayName"].lower()] = _m
    _BOX_TEAMS[_m["abbr"]] = _m
    _BOX_TEAMS[_m["id"]] = _m


def _sched_event(eid, week, opp_id, state):
    return {"id": eid, "date": "2026-10-04T17:00Z", "week": {"number": week},
            "competitions": [{"status": {"type": {"state": state}},
                              "competitors": [{"team": {"id": "19"}}, {"team": {"id": opp_id}}]}]}


_GIANTS_SCHEDULE = {"byeWeek": 9, "events": [
    _sched_event("e3", 3, "12", "post"),
    _sched_event("e4", 4, "22", "post"),
    _sched_event("e5", 5, "12", "pre"),
]}

_SUMMARY = {
    "header": {"competitions": [{"status": {"type": {"state": "post", "detail": "Final"}},
        "competitors": [
            {"homeAway": "away", "score": "24", "team": {"abbreviation": "ARI", "displayName": "Arizona Cardinals"},
             "linescores": [{"displayValue": v} for v in ("14", "3", "7", "0")]},
            {"homeAway": "home", "score": "36", "team": {"abbreviation": "NYG", "displayName": "New York Giants"},
             "linescores": [{"displayValue": v} for v in ("3", "16", "8", "9")]}]}]},
    "gameInfo": {"venue": {"fullName": "MetLife Stadium"}},
    "boxscore": {"teams": [
        {"team": {"abbreviation": "ARI"}, "statistics": [{"label": "Total Yards", "displayValue": "270"},
                                                         {"label": "Turnovers", "displayValue": "3"}]},
        {"team": {"abbreviation": "NYG"}, "statistics": [{"label": "Total Yards", "displayValue": "319"},
                                                         {"label": "Turnovers", "displayValue": "3"}]}]},
    "leaders": [{"team": {"abbreviation": "NYG"}, "leaders": [
        {"displayName": "Passing Yards", "leaders": [
            {"displayValue": "18/29, 250 YDS", "athlete": {"displayName": "Jameis Winston"}}]}]}],
    "scoringPlays": [{"period": {"number": 4}, "clock": {"displayValue": "0:00"},
                      "team": {"abbreviation": "NYG"}, "text": "Deonte Banks 98 Yd Interception Return",
                      "awayScore": 24, "homeScore": 36}],
}


class TestBoxScore:
    @pytest.fixture(autouse=True)
    def box_env(self):
        _client_mod._TEAM_CACHE = _BOX_TEAMS
        _client_mod._TEAM_CACHE_LAST = datetime.datetime.now().timestamp() + 9999
        _client_mod._SUMMARY_CACHE.clear()
        self.calls = []

        def fake_fetch(url, params=None, headers=None):
            self.calls.append((url, params))
            if url.startswith("sched/"):
                return _GIANTS_SCHEDULE
            return _SUMMARY
        with patch.object(_client_mod, "fetch_json", side_effect=fake_fetch):
            yield
        _client_mod._TEAM_CACHE = {}
        _client_mod._TEAM_CACHE_LAST = 0
        _client_mod._SUMMARY_CACHE.clear()

    def test_latest_started_game_is_used(self):
        _client_mod.get_box_score("New York Giants")
        assert ("e4" in str(self.calls[-1][1]))  # week 5 hasn't started

    def test_opponent_selects_matchup(self):
        _client_mod.get_box_score("New York Giants", opponent="Kansas City Chiefs")
        assert self.calls[-1][1] == {"event": "e3"}

    def test_week_selects_game(self):
        _client_mod.get_box_score("New York Giants", week=3)
        assert self.calls[-1][1] == {"event": "e3"}

    def test_output_has_line_score_stats_leaders_scoring_and_venue(self):
        out = _client_mod.get_box_score("New York Giants")
        assert "Arizona Cardinals 24 @ New York Giants 36" in out
        assert "MetLife Stadium" in out
        assert "| NYG | 3 | 16 | 8 | 9 | **36** |" in out
        assert "| Total Yards | 270 | 319 |" in out
        assert "Jameis Winston" in out
        assert "98 Yd Interception Return" in out and "(ARI 24-36 NYG)" in out

    def test_bye_week_is_explained(self):
        assert "on bye in Week 9" in _client_mod.get_box_score("New York Giants", week=9)

    def test_no_game_yet_against_opponent(self):
        out = _client_mod.get_box_score("New York Giants", opponent="Arizona Cardinals", week=5)
        assert "haven't played" in out

    def test_final_summary_is_cached(self):
        _client_mod.get_box_score("New York Giants")
        _client_mod.get_box_score("New York Giants")
        summary_calls = [c for c in self.calls if not c[0].startswith("sched/")]
        assert len(summary_calls) == 1


# ─── Division standings & playoff picture ─────────────────────────

def _entry(name, abbr, w, l, seed, div="1-0", diff="+5", streak="W1", clincher=None):
    stats = [{"name": "wins", "displayValue": str(w)}, {"name": "losses", "displayValue": str(l)},
             {"name": "ties", "displayValue": "0"}, {"name": "playoffSeed", "displayValue": str(seed)},
             {"name": "divisionRecord", "displayValue": div},
             {"name": "differential", "displayValue": diff}, {"name": "streak", "displayValue": streak}]
    if clincher:
        stats.append({"name": "clincher", "displayValue": clincher})
    return {"team": {"displayName": name, "abbreviation": abbr}, "stats": stats}


def _div(name, entries):
    return {"name": name, "standings": {"entries": entries}}


# AFC: 4 divisions x 2 teams is enough for seeds 1-8.
LEVEL3_STANDINGS = {"children": [
    {"name": "American Football Conference", "children": [
        _div("AFC East", [_entry("Miami Dolphins", "MIA", 0, 4, 13), _entry("Buffalo Bills", "BUF", 3, 1, 3)]),
        _div("AFC North", [_entry("Baltimore Ravens", "BAL", 3, 1, 5), _entry("Cleveland Browns", "CLE", 3, 1, 4)]),
        _div("AFC South", [_entry("Jacksonville Jaguars", "JAX", 3, 1, 2), _entry("Indianapolis Colts", "IND", 2, 2, 8)]),
        _div("AFC West", [_entry("Kansas City Chiefs", "KC", 4, 0, 1, clincher="z"),
                          _entry("Las Vegas Raiders", "LV", 3, 1, 6)]),
    ]},
    {"name": "National Football Conference", "children": [
        _div("NFC East", [_entry("Philadelphia Eagles", "PHI", 2, 2, 11), _entry("New York Giants", "NYG", 3, 1, 3)]),
    ]},
]}


class TestDivisionStandings:
    @pytest.fixture(autouse=True)
    def standings(self):
        with patch.object(_client_mod, "fetch_json", return_value=LEVEL3_STANDINGS) as f, \
             patch.object(_client_mod, "_current_nfl_week", return_value=5):
            self.fetch = f
            yield

    def test_division_table_sorted_by_record(self):
        out = _client_mod.get_standings(division="NFC East")
        assert "NFC East Standings" in out
        assert out.index("| Giants") < out.index("| Eagles")
        assert "| Giants | 3-1 | 1-0 | +5 | W1 | 3 |" in out

    def test_team_shows_division_and_seed(self):
        with patch.object(_client_mod, "find_team", return_value={"displayName": "Baltimore Ravens"}):
            out = _client_mod.get_standings("Ravens")
        assert "AFC North Standings" in out
        assert "| **Ravens** |" in out  # highlighted
        assert "Standings** — Baltimore Ravens" in out  # full name in the heading
        assert "#5 seed** in the AFC (in playoff position)" in out

    def test_team_outside_playoffs(self):
        with patch.object(_client_mod, "find_team", return_value={"displayName": "Philadelphia Eagles"}):
            out = _client_mod.get_standings("Eagles")
        assert "outside the playoff spots" in out

    def test_conference_filter(self):
        out = _client_mod.get_standings(conference="nfc")
        assert "NFC East" in out and "AFC East" not in out

    def test_requests_division_level_data(self):
        _client_mod.get_standings()
        assert self.fetch.call_args.kwargs.get("params") == {"level": 3}

    def test_playoff_picture_seeds_roles_and_hunt(self):
        out = _client_mod.get_playoff_picture(conference="AFC")
        assert "1. Kansas City Chiefs (4-0) — AFC West leader, clinched #1 seed" in out
        assert "5. Baltimore Ravens (3-1) — wild card" in out
        assert "*In the hunt:* Indianapolis Colts (2-2, 1 GB)" in out
        assert "NFC" not in out.split("Playoff Picture")[1]

    def test_playoff_picture_both_conferences(self):
        out = _client_mod.get_playoff_picture()
        assert "**AFC**" in out and "**NFC**" in out
        assert "heading into Week 5" in out


# ─── Team rankings ────────────────────────────────────────────────

def _team_stats_payload(pts, pts_allowed, rush_allowed, sacks_taken=5, def_sacks=8):
    own = [{"name": "passing", "stats": [{"name": "totalPointsPerGame", "value": pts},
                                         {"name": "sacks", "value": sacks_taken}]},
           {"name": "general", "stats": [{"name": "gamesPlayed", "value": 4.0}]},
           {"name": "miscellaneous", "stats": [{"name": "turnOverDifferential", "value": 1.0}]}]
    opp = [{"name": "passing", "stats": [{"name": "totalPointsPerGame", "value": pts_allowed},
                                         {"name": "sacks", "value": def_sacks}]},
           {"name": "rushing", "stats": [{"name": "rushingYardsPerGame", "value": rush_allowed}]}]
    return {"results": {"stats": {"categories": own}, "opponent": opp}}


# 30 filler teams + Bills (best offense, worst defense) + Falcons (best run D).
_RANK_TEAMS = [{"id": str(i), "displayName": f"Team {i}", "abbr": f"t{i}"} for i in range(30)]
_RANK_TEAMS += [{"id": "bills", "displayName": "Buffalo Bills", "abbr": "buf"},
                {"id": "atl", "displayName": "Atlanta Falcons", "abbr": "atl"}]
_RANK_PAYLOADS = {str(i): _team_stats_payload(20 + i * 0.1, 20, 100 + i) for i in range(30)}
_RANK_PAYLOADS["bills"] = _team_stats_payload(31.8, 30.0, 116)
_RANK_PAYLOADS["atl"] = _team_stats_payload(20, 20, 48.2)


class TestTeamRankings:
    @pytest.fixture(autouse=True)
    def rank_env(self):
        _client_mod._TEAM_STATS_CACHE.update(at=0.0, data=None)
        fetch = lambda url, params=None, headers=None: _RANK_PAYLOADS.get(url.split("/teams/")[1].split("/")[0], {})
        with patch.object(_client_mod, "_load_static_data", return_value=_RANK_TEAMS), \
             patch.object(_client_mod, "fetch_json", side_effect=fetch) as f, \
             patch.object(_client_mod, "find_team",
                          side_effect=lambda q: {"buffalo bills": {"abbr": "buf"}}.get((q or "").lower())):
            self.fetch = f
            yield
        _client_mod._TEAM_STATS_CACHE.update(at=0.0, data=None)

    def test_best_offense_ranks_first(self):
        out = _client_mod.get_team_rankings("Buffalo Bills")
        assert "| Points per game | 31.8 | 1st |" in out

    def test_lower_is_better_for_defense(self):
        out = _client_mod.get_team_rankings("Buffalo Bills")
        assert "| Points allowed per game | 30 | 32nd |" in out
        assert "Weaknesses (bottom 5): " in out and "Points allowed per game" in out.split("Weaknesses")[1]

    def test_ties_are_marked(self):
        out = _client_mod.get_team_rankings("Buffalo Bills")
        assert "| Sacks | 8 | T-1st |" in out  # every team has 8

    def test_leaderboard_focus(self):
        out = _client_mod.get_team_rankings(focus="rush_defense")
        assert "Rushing yards allowed per game" in out
        assert out.splitlines()[1] == "- **1st:** Atlanta Falcons — 48.2"

    def test_default_leaderboard_has_offense_and_defense(self):
        out = _client_mod.get_team_rankings()
        assert "Points per game" in out and "Points allowed per game" in out

    def test_cached_after_first_load(self):
        _client_mod.get_team_rankings("Buffalo Bills")
        calls = self.fetch.call_count
        _client_mod.get_team_rankings(focus="sacks")
        assert self.fetch.call_count == calls

    def test_unknown_team(self):
        assert "couldn't find team stats" in _client_mod.get_team_rankings("Nowhere Nobodies")

    def test_too_many_failures_returns_message(self):
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "x"}):
            _client_mod._TEAM_STATS_CACHE.update(at=0.0, data=None)
            assert "couldn't load team stats" in _client_mod.get_team_rankings()



# ─── Postseason results, prospects precedence, rookie leaders ─────

def _ps_event(winner, w, loser, l, note=""):
    return {"date": "2026-02-08T23:30Z", "competitions": [{
        "status": {"type": {"state": "post"}}, "venue": {"fullName": "Levi's Stadium"},
        "notes": [{"headline": note}] if note else [],
        "competitors": [{"winner": True, "score": w, "team": {"displayName": winner}},
                        {"winner": False, "score": l, "team": {"displayName": loser}}]}]}


_PS_WEEKS = {1: [_ps_event("Buffalo Bills", "31", "Denver Broncos", "7")],
             2: [], 3: [], 5: [_ps_event("Seattle Seahawks", "29", "New England Patriots", "13",
                                          "Super Bowl LX")]}


class TestPostseason:
    @pytest.fixture(autouse=True)
    def ps_env(self):
        _client_mod._POSTSEASON_CACHE.clear()
        fetch = lambda url, params=None, headers=None: {"events": _PS_WEEKS.get(params["week"], [])}
        with patch.object(_client_mod, "fetch_json", side_effect=fetch) as f:
            self.fetch = f
            yield
        _client_mod._POSTSEASON_CACHE.clear()

    def test_super_bowl_only(self):
        out = _client_mod.get_postseason_results(2025, super_bowl_only=True)
        assert "Super Bowl LX: **Seattle Seahawks 29**, New England Patriots 13 at Levi's Stadium" in out
        assert "Wild Card" not in out

    def test_full_bracket_skips_empty_rounds(self):
        out = _client_mod.get_postseason_results(2025)
        assert "**Wild Card**" in out and "**Buffalo Bills 31**" in out
        assert "Divisional" not in out

    def test_default_season_before_february_is_last_season(self):
        with patch.object(_client_mod, "_current_nfl_season_year", return_value=2026):
            out = _client_mod.get_postseason_results()
        assert "2025 NFL Playoffs" in out
        assert self.fetch.call_args.kwargs["params"]["dates"] == 2025

    def test_completed_postseason_is_cached(self):
        _client_mod.get_postseason_results(2025)
        calls = self.fetch.call_count
        _client_mod.get_postseason_results(2025)
        assert self.fetch.call_count == calls


class TestProspectPrecedence:
    def test_drafted_prospect_gets_nfl_profile(self):
        _client_mod._PLAYER_CACHE = {"hunter": {
            "player_id": "hunter", "full_name": "Travis Hunter", "position": "DB",
            "team": "JAX", "active": True, "years_exp": 1}}
        _client_mod._PROSPECTS = _build_lookup([{"name": "Travis Hunter", "school": "Colorado",
                                                 "pos": "WR/CB", "stats": "x"}])
        try:
            with patch.object(_client_mod, "get_fantasy_player_stats", return_value="0 pts"):
                out = _client_mod.get_player_profile_smart("travis hunter")
        finally:
            _client_mod._PROSPECTS = {}
        assert "Active: Travis Hunter" in out and "JAX" in out

    def test_college_player_still_gets_prospect_card(self):
        _client_mod._PROSPECTS = _build_lookup([{"name": "Arch Manning", "school": "Texas",
                                                 "pos": "QB", "stats": "x"}])
        try:
            out = _client_mod.get_player_profile_smart("arch manning")
        finally:
            _client_mod._PROSPECTS = {}
        assert "Prospect: Arch Manning" in out


class TestRookieLeaders:
    def test_rookies_only(self):
        _client_mod._PLAYER_CACHE = {
            "r1": {"full_name": "Rookie Star", "position": "WR", "team": "CLE", "years_exp": 0},
            "v1": {"full_name": "Vet Star", "position": "WR", "team": "MIN", "years_exp": 6}}
        stats = {"r1": {"pts_ppr": 55.4, "gp": 4}, "v1": {"pts_ppr": 90.0, "gp": 4}}
        with patch.object(_client_mod, "_get_stats", return_value=stats), \
             patch.object(_client_mod, "_current_nfl_week", return_value=5):
            out = _client_mod.get_league_leaders("pts_ppr", rookies_only=True)
        assert "Rookie PPR fantasy points" in out
        assert "Rookie Star" in out and "Vet Star" not in out



# ─── Live in-game situation ───────────────────────────────────────

_LIVE_TEAMS = [{"homeAway": "home", "team": {"id": "6", "abbreviation": "DAL"}},
               {"homeAway": "away", "team": {"id": "27", "abbreviation": "TB"}}]


class TestLiveSituation:
    def test_possession_down_distance_red_zone_last_play(self):
        sit = {"possession": "6", "downDistanceText": "2nd & 7 at TB 15", "isRedZone": True,
               "lastPlay": {"text": "Dak Prescott pass short right to CeeDee Lamb for 9 yards"}}
        out = _client_mod._live_situation(sit, _LIVE_TEAMS)
        assert out == ("🏈 DAL ball, 2nd & 7 at TB 15 · 🔴 red zone — "
                       "last play: Dak Prescott pass short right to CeeDee Lamb for 9 yards")

    def test_between_plays_without_possession(self):
        out = _client_mod._live_situation({"lastPlay": {"text": "End of 1st Quarter"}}, _LIVE_TEAMS)
        assert out == "last play: End of 1st Quarter"

    def test_no_situation(self):
        assert _client_mod._live_situation(None, _LIVE_TEAMS) == ""

    def test_live_scoreboard_line_includes_situation(self):
        event = {"date": "2026-10-09T00:15Z", "competitions": [{
            "status": {"type": {"state": "in", "shortDetail": "2nd 4:12"}},
            "competitors": [
                {"homeAway": "home", "score": "10", "team": {"id": "6", "displayName": "Dallas Cowboys", "abbreviation": "DAL"}},
                {"homeAway": "away", "score": "7", "team": {"id": "27", "displayName": "Tampa Bay Buccaneers", "abbreviation": "TB"}}],
            "situation": {"possession": "27", "downDistanceText": "3rd & 2 at DAL 40"}}]}
        with patch.object(_client_mod, "fetch_json", return_value={"events": [event]}):
            out = _client_mod.get_live_scores()
        assert "Live Right Now" in out
        assert "🏈 TB ball, 3rd & 2 at DAL 40" in out



class TestDraftContext:
    def test_lists_rookie_class_and_curated_prospects(self):
        _client_mod._PLAYER_CACHE = {
            "d": {"full_name": "Caleb Downs", "position": "DB", "team": "DAL", "college": "Ohio State",
                  "active": True, "years_exp": 0, "search_rank": 40},
            "v": {"full_name": "Ryan Williams", "position": "LB", "team": "BUF",
                  "active": True, "years_exp": 3, "search_rank": 900},
            "u": {"full_name": "Unranked Rookie", "position": "OL", "team": "NYJ",
                  "active": True, "years_exp": 0, "search_rank": 9999999}}
        _client_mod._PROSPECTS = _build_lookup([{"name": "Arch Manning", "school": "Texas", "pos": "QB"}])
        try:
            with patch.object(_client_mod, "_current_nfl_season_year", return_value=2026):
                out = _client_mod.get_draft_context()
        finally:
            _client_mod._PROSPECTS = {}
        assert "ALREADY DRAFTED" in out and "2026 NFL rookie class" in out
        assert "- Caleb Downs (DB, DAL, from Ohio State)" in out
        assert "Ryan Williams" not in out      # veteran, not this draft class
        assert "Unranked Rookie" not in out    # obscure rookies are noise
        assert "- Arch Manning (QB, Texas)" in out


class TestLiveBoxScoreSituation:
    def test_live_box_score_takes_situation_from_scoreboard(self):
        live_summary = json.loads(json.dumps(_SUMMARY))
        comp = live_summary["header"]["competitions"][0]
        comp["status"]["type"]["state"] = "in"
        comp["competitors"][0]["team"]["id"] = "22"
        scoreboard = {"events": [{"id": "e4", "competitions": [{"situation": {
            "possession": "22", "downDistanceText": "3rd & 4 at NYG 15",
            "lastPlay": {"text": " Pass complete for 4 yards."}}}]}]}
        schedule = {"events": [dict(_sched_event("e4", 4, "22", "in"))]}

        def fetch(url, params=None, headers=None):
            if url.startswith("sched/"):
                return schedule
            if params == {"event": "e4"}:
                return live_summary
            return scoreboard
        _client_mod._TEAM_CACHE = _BOX_TEAMS
        _client_mod._TEAM_CACHE_LAST = datetime.datetime.now().timestamp() + 9999
        _client_mod._SUMMARY_CACHE.clear()
        try:
            with patch.object(_client_mod, "fetch_json", side_effect=fetch):
                out = _client_mod.get_box_score("New York Giants")
        finally:
            _client_mod._TEAM_CACHE = {}
            _client_mod._TEAM_CACHE_LAST = 0
            _client_mod._SUMMARY_CACHE.clear()
        assert "🔴 LIVE" in out
        assert "**Right now:** 🏈 ARI ball, 3rd & 4 at NYG 15 — last play: Pass complete for 4 yards." in out


class TestTeamRecords:
    def test_records_for_sidebar_card(self):
        with patch.object(_client_mod, "fetch_json", return_value=LEVEL3_STANDINGS):
            records = _client_mod.get_team_records()
        assert records["Kansas City Chiefs"] == {"record": "4-0", "division": "AFC West",
                                                 "seed": 1, "streak": "W1"}

    def test_unavailable_standings_give_empty_dict(self):
        with patch.object(_client_mod, "fetch_json", return_value={"__error": "x"}):
            assert _client_mod.get_team_records() == {}



class TestRosteredPreference:
    def test_rostered_player_beats_same_name_free_agents(self):
        _client_mod._PLAYER_CACHE = {
            "qb": {"full_name": "Jalen Hurts", "position": "QB", "team": "PHI", "active": True, "years_exp": 6},
            "fa1": {"full_name": "Jalen Hurts", "position": "WR", "team": None, "active": True},
            "fa2": {"full_name": "Jalen Hurts", "position": "DL", "team": None, "active": True},
        }
        with patch.object(_client_mod, "get_fantasy_player_stats", return_value="0 pts"):
            out = _client_mod.get_player_profile_smart("jalen hurts")
        assert isinstance(out, str) and "PHI" in out

    def test_two_rostered_players_still_ask(self):
        _client_mod._PLAYER_CACHE = {
            "a": {"full_name": "Justin Jefferson", "position": "WR", "team": "MIN", "active": True},
            "b": {"full_name": "Justin Jefferson", "position": "LB", "team": "CLE", "active": True},
            "c": {"full_name": "Justin Jefferson", "position": "S", "team": None, "active": True},
        }
        out = _client_mod.get_player_profile_smart("justin jefferson")
        assert isinstance(out, dict) and len(out["matches"]) == 2


def test_seed_sentence_is_not_part_of_the_table():
    """A sentence directly after a Markdown table renders as an extra row."""
    with patch.object(_client_mod, "fetch_json", return_value=LEVEL3_STANDINGS), \
         patch.object(_client_mod, "find_team", return_value={"displayName": "Baltimore Ravens"}):
        out = _client_mod.get_standings("Ravens")
    table_end = out.rindex("|")
    assert out[table_end:].startswith("|\n\nBaltimore Ravens are the")


def test_standings_table_uses_short_clinch_codes_with_key():
    """Full clinch phrases in the Team column made the table too wide for phones."""
    _standings_table = _client_mod._standings_table
    rows = [dict(name="Kansas City Chiefs", record="11-2", div="5-0", diff="+120", streak="W5",
                 seed=1, clinch="clinched playoff berth", clinch_code="x"),
            dict(name="Denver Broncos", record="7-6", div="2-3", diff="+5", streak="W1",
                 seed=None, clinch="", clinch_code="")]
    out = _standings_table(rows)
    assert "| Chiefs (x) |" in out[2]
    assert "clinched" not in "\n".join(out[:4])
    assert out[-2] == "" and out[-1] == "_x = clinched playoff berth_"
    assert _standings_table(rows[1:])[-1].startswith("| Broncos |")  # no key when nobody clinched
