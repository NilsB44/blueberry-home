"""Module registry: every feature in the hub is listed here so the dashboard can render tiles.

To add a module, give it a package under app/modules/, include its router in app/main.py and
list it here. The list is in priority order: the home screen shows tiles in this order.
"""

from typing import Literal

from pydantic import BaseModel

# The home-screen folder a module starts in (none: on the home screen itself); people can move
# it from there.
Folder = Literal["games"]


class ModuleInfo(BaseModel):
    id: str
    name: str
    description: str
    icon: str
    path: str
    folder: Folder | None = None
    # Only shown to the hub's owner.
    owner_only: bool = False


MODULES: list[ModuleInfo] = [
    ModuleInfo(
        id="trading",
        name="Trading",
        description="Index levels from your analyses, live IG prices and alerts near a level.",
        icon="📉",
        path="/trading",
        owner_only=True,
    ),
    ModuleInfo(
        id="economy",
        name="Economy",
        description="Net worth, subscriptions and purchase rules before you buy.",
        icon="💰",
        path="/economy",
        owner_only=True,
    ),
    ModuleInfo(
        id="goals",
        name="Goals",
        description="Life goals like books, languages and the gym, beside your money goals.",
        icon="🎯",
        path="/goals",
        owner_only=True,
    ),
    ModuleInfo(
        id="dating",
        name="Dating",
        description="Swipes, matches and dates from Tinder and Hinge exports or typed in.",
        icon="💘",
        path="/dating",
        owner_only=True,
    ),
    ModuleInfo(
        id="files",
        name="Files",
        description="Shared and private folders: send from the phone, grab it on the laptop.",
        icon="📁",
        path="/files",
    ),
    ModuleInfo(
        id="network",
        name="Monitoring",
        description="Who's on the Wi-Fi, internet speed and uptime, the Pi, and scheduled jobs.",
        icon="📶",
        path="/network",
    ),
    ModuleInfo(
        id="security",
        name="Security",
        description="Away access, signed-in devices and the weekly check of the hub and Pi.",
        icon="🔒",
        path="/security",
        owner_only=True,
    ),
    ModuleInfo(
        id="earn",
        name="Earn apps",
        description="Whether the earn apps are running, their traffic and latest logs.",
        icon="💸",
        path="/earn",
        owner_only=True,
    ),
    ModuleInfo(
        id="plants",
        name="Plants",
        description="The plan for sensors and self-watering, one microcontroller per plant.",
        icon="🌱",
        path="/plants",
    ),
    ModuleInfo(
        id="costs",
        name="Costs",
        description="What the project has cost in SEK, against what the earn apps made.",
        icon="🧾",
        path="/costs",
        owner_only=True,
    ),
    ModuleInfo(
        id="poker",
        name="Poker",
        description="Pre-flop equity, hand calculator and home-game settle-up.",
        icon="♠️",
        path="/poker",
        folder="games",
    ),
    ModuleInfo(
        id="tetris",
        name="Tetris",
        description="Solo or against everyone on the Wi-Fi, with a few power-ups.",
        icon="🧱",
        path="/tetris",
        folder="games",
    ),
    # Nils plays on chess.com, so the tile links to that profile rather than a game.
    ModuleInfo(
        id="chess",
        name="Chess",
        description="Add Nils on chess.com and send a challenge.",
        icon="♟️",
        path="https://www.chess.com/member/5ch4ckb01_1337",
        folder="games",
    ),
]
