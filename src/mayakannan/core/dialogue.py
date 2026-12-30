"""Personality, multilingual dialogue library (EN/ML/Manglish/Mixed) & selector."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable, Literal, Protocol

from .animation import CharacterState

PersonalityMode = Literal["best_friend", "strict", "soft", "silent_focus"]
LanguageMode = Literal["en", "ml", "manglish", "mixed"]

PERSONALITY_LABELS: dict[str, str] = {
    "best_friend": "Best Friend",
    "strict": "Strict Accountability",
    "soft": "Soft Motivation",
    "silent_focus": "Silent Focus",
}

LANGUAGE_LABELS: dict[str, str] = {
    "en": "English",
    "ml": "Malayalam (മലയാളം)",
    "manglish": "Manglish",
    "mixed": "Mixed (Natural)",
}


@dataclass(frozen=True)
class DialogueOption:
    """Interactive response button shown inside the conversation bubble."""

    id: str
    label: str


@dataclass(frozen=True)
class DialogueEntry:
    """A single localized, personality-tagged dialogue template."""

    key: str
    text: str
    language: str  # "en" | "ml" | "manglish"
    personalities: tuple[str, ...]
    category: str  # greeting | talk | motivate | how_are_you | checkin | quiet_ack | response_*
    emotion: CharacterState
    time_band: str = "any"  # any | morning | afternoon | evening | night


@dataclass(frozen=True)
class DialogueMessage:
    """Resolved dialogue ready to display in a conversation bubble."""

    key: str
    text: str
    language: str
    personality: str
    emotion: CharacterState
    options: tuple[DialogueOption, ...] = ()


DEFAULT_CHECKIN_OPTIONS: tuple[DialogueOption, ...] = (
    DialogueOption("good", "I'm doing good"),
    DialogueOption("working", "I'm working"),
    DialogueOption("tired", "I'm tired"),
    DialogueOption("later", "Talk later"),
)

# Curated, natural offline dialogue templates (zero awkward literal translations).
DIALOGUE_LIBRARY: tuple[DialogueEntry, ...] = (
    # --- Best Friend / Playful / Natural ---
    DialogueEntry("bf_greet_eve_mlg_1", "{name}ii! Entha paripadi? Innu namukk enthenkilum adipoli aayi cheyyam!", "manglish", ("best_friend",), "greeting", CharacterState.WAVING, "evening"),
    DialogueEntry("bf_greet_eve_en_1", "Hey {name}! Evening check-in time — how did today treat you?", "en", ("best_friend",), "greeting", CharacterState.WAVING, "evening"),
    DialogueEntry("bf_greet_morn_mlg_1", "Good morning {name}! Innu fresh start aanu, ready aano?", "manglish", ("best_friend",), "greeting", CharacterState.HAPPY, "morning"),
    DialogueEntry("bf_greet_morn_ml_1", "സുപ്രഭാതം {name}! ഇന്നൊരു നല്ല ദിവസമാകട്ടെ!", "ml", ("best_friend", "soft"), "greeting", CharacterState.HAPPY, "morning"),
    DialogueEntry("bf_greet_aft_en_1", "Afternoon {name}! Quick stretch, sip some water, then crush the next hour.", "en", ("best_friend",), "greeting", CharacterState.HAPPY, "afternoon"),
    DialogueEntry("bf_greet_night_mlg_1", "{name}, rathri aayallo! Onnu calm aayi wind down cheyyam.", "manglish", ("best_friend", "soft"), "greeting", CharacterState.SLEEPING, "night"),
    DialogueEntry("bf_talk_mlg_1", "{name}ii! Innu namukk enthokkeya cheyyan ullath?", "manglish", ("best_friend",), "talk", CharacterState.TALKING),
    DialogueEntry("bf_talk_mlg_2", "Hey {name}, oru cheriya break edukkam, ennit double energy-ode back varam!", "manglish", ("best_friend",), "talk", CharacterState.HAPPY),
    DialogueEntry("bf_talk_en_1", "Hey {name}, I'm right here in your corner. What's the one thing you'd feel proud finishing today?", "en", ("best_friend",), "talk", CharacterState.TALKING),
    DialogueEntry("bf_talk_en_2", "Okay real talk, {name} — did you drink water recently or am I going to give you the look?", "en", ("best_friend",), "talk", CharacterState.PLAYFULLY_ANGRY),
    DialogueEntry("bf_talk_ml_1", "{name}! ഇന്ന് നിന്റെ പ്ലാൻ എന്തൊക്കെയാ? ഞാൻ കൂടെയുണ്ട്!", "ml", ("best_friend",), "talk", CharacterState.WAVING),
    DialogueEntry("bf_talk_ml_2", "കുറച്ച് വെള്ളം കുടിക്കൂ {name}, പിന്നെ നമുക്ക് മുന്നോട്ട് പോകാം.", "ml", ("best_friend", "soft"), "talk", CharacterState.CONCERNED),
    DialogueEntry("bf_mot_mlg_1", "Adipoli! Proud of you, {name}!", "manglish", ("best_friend", "soft"), "motivate", CharacterState.CELEBRATING),
    DialogueEntry("bf_mot_mlg_2", "Ninte effort okke count aakum, {name}. One tiny win right now!", "manglish", ("best_friend",), "motivate", CharacterState.EXCITED),
    DialogueEntry("bf_mot_en_1", "You've got way more spark than you think, {name}. Let's knock out one tiny step!", "en", ("best_friend",), "motivate", CharacterState.EXCITED),
    DialogueEntry("bf_mot_ml_1", "അടിപൊളി {name}! നീ വിചാരിക്കുന്നതിലും ശക്തയാണ്!", "ml", ("best_friend",), "motivate", CharacterState.CELEBRATING),
    DialogueEntry("bf_how_en_1", "Feathers fluffed and spirits high! Mostly just cheering for you, {name}.", "en", ("best_friend",), "how_are_you", CharacterState.HAPPY),
    DialogueEntry("bf_how_mlg_1", "Njan super aanu {name}! Ninne kanan kittiyappo pinne full happy!", "manglish", ("best_friend",), "how_are_you", CharacterState.EXCITED),
    DialogueEntry("bf_how_ml_1", "ഞാൻ സൂപ്പറാണ് {name}! നിന്നെ കാണുമ്പോൾ തന്നെ സന്തോഷം!", "ml", ("best_friend",), "how_are_you", CharacterState.HAPPY),
    DialogueEntry("bf_checkin_en_1", "Hey {name}! How are you doing today?", "en", ("best_friend", "soft"), "checkin", CharacterState.WAVING),
    DialogueEntry("bf_checkin_mlg_1", "Hey {name}! Innu engane undu? Sukham aano?", "manglish", ("best_friend",), "checkin", CharacterState.WAVING),
    DialogueEntry("bf_checkin_ml_1", "ഹായ് {name}! ഇന്ന് എങ്ങനെയുണ്ട്?", "ml", ("best_friend", "soft"), "checkin", CharacterState.WAVING),

    # --- Strict Accountability Mode ---
    DialogueEntry("st_greet_en_1", "Hey {name}, are you following your path?", "en", ("strict",), "greeting", CharacterState.THINKING),
    DialogueEntry("st_greet_mlg_1", "Dei {name}, ninte goals okke maranno?", "manglish", ("strict",), "greeting", CharacterState.PLAYFULLY_ANGRY),
    DialogueEntry("st_talk_en_1", "{name}, remember the promises you made to yourself. Let's get back to work.", "en", ("strict",), "talk", CharacterState.PLAYFULLY_ANGRY),
    DialogueEntry("st_talk_en_2", "Less scrolling, more building, {name}. Pick your next priority and lock in for 20 minutes.", "en", ("strict",), "talk", CharacterState.THINKING),
    DialogueEntry("st_talk_mlg_1", "{name}, excuses venda — oru focused step ippo thanne thudangam.", "manglish", ("strict",), "talk", CharacterState.PLAYFULLY_ANGRY),
    DialogueEntry("st_talk_ml_1", "{name}, നിന്റെ ലക്ഷ്യങ്ങൾ മറക്കരുത്. ഇപ്പോൾ തന്നെ ഒരു ചെറിയ ചുവട് വയ്ക്കൂ.", "ml", ("strict",), "talk", CharacterState.THINKING),
    DialogueEntry("st_mot_en_1", "Discipline today is freedom tomorrow, {name}. You didn't come this far to drift.", "en", ("strict",), "motivate", CharacterState.EXCITED),
    DialogueEntry("st_mot_mlg_1", "Start cheythaal paathi jeyichu, {name}. Focus mode ON!", "manglish", ("strict",), "motivate", CharacterState.EXCITED),
    DialogueEntry("st_mot_ml_1", "തുടങ്ങിയാൽ പകുതി ജയിച്ചു, {name}. ഇപ്പോൾ ശ്രദ്ധ കേന്ദ്രീകരിക്കൂ!", "ml", ("strict",), "motivate", CharacterState.EXCITED),
    DialogueEntry("st_how_en_1", "I'm ready when you are, {name}. Let's turn plans into progress.", "en", ("strict",), "how_are_you", CharacterState.WAITING),
    DialogueEntry("st_how_mlg_1", "Njan ready aanu {name}. Pakshe ninte turn aanu ippo!", "manglish", ("strict",), "how_are_you", CharacterState.PLAYFULLY_ANGRY),
    DialogueEntry("st_how_ml_1", "ഞാൻ തയ്യാറാണ് {name}. ഇനി നിന്റെ ഊഴമാണ്!", "ml", ("strict",), "how_are_you", CharacterState.THINKING),
    DialogueEntry("st_checkin_en_1", "{name}, quick accountability check — where are you right now?", "en", ("strict",), "checkin", CharacterState.THINKING),
    DialogueEntry("st_checkin_mlg_1", "{name}, honest check-in! Ippo entha status?", "manglish", ("strict",), "checkin", CharacterState.THINKING),
    DialogueEntry("st_checkin_ml_1", "{name}, സത്യസന്ധമായി പറയൂ — ഇപ്പോൾ എന്താണ് അവസ്ഥ?", "ml", ("strict",), "checkin", CharacterState.THINKING),

    # --- Soft Motivation Mode ---
    DialogueEntry("sf_greet_en_1", "Hey {name}, glad to see you. No rush — we'll take today gently.", "en", ("soft",), "greeting", CharacterState.HAPPY),
    DialogueEntry("sf_greet_mlg_1", "{name}, deep breath edukk. Innu nalloru rhythm-il pokam.", "manglish", ("soft",), "greeting", CharacterState.HAPPY),
    DialogueEntry("sf_talk_en_1", "It's okay to take things slowly today. One small step is enough to begin.", "en", ("soft",), "talk", CharacterState.CONCERNED),
    DialogueEntry("sf_talk_mlg_1", "Ellam oru divasam kond nadakkilla. Pakshe innu oru step edukkam.", "manglish", ("soft", "best_friend"), "talk", CharacterState.HAPPY),
    DialogueEntry("sf_talk_mlg_2", "Rest edukkunnath lazy aayath kondalla.", "manglish", ("soft", "best_friend"), "talk", CharacterState.CONCERNED),
    DialogueEntry("sf_talk_ml_1", "എല്ലാം ഒരു ദിവസം കൊണ്ട് നടക്കില്ല, {name}. ഇന്ന് ഒരു ചെറിയ ചുവട് മതി.", "ml", ("soft",), "talk", CharacterState.HAPPY),
    DialogueEntry("sf_mot_en_1", "Progress doesn't have to be loud, {name}. Showing up gently still counts.", "en", ("soft",), "motivate", CharacterState.HAPPY),
    DialogueEntry("sf_mot_mlg_1", "Nee cheyyunnath valare nallathanu, {name}. Keep going softly!", "manglish", ("soft",), "motivate", CharacterState.CELEBRATING),
    DialogueEntry("sf_mot_ml_1", "നീ നന്നായി ശ്രമിക്കുന്നുണ്ട്, {name}. സ്വയം വിശ്വസിക്കൂ.", "ml", ("soft",), "motivate", CharacterState.HAPPY),
    DialogueEntry("sf_how_en_1", "Calm and cozy right here beside you, {name}.", "en", ("soft",), "how_are_you", CharacterState.HAPPY),
    DialogueEntry("sf_how_mlg_1", "Shantham aayi ivide thanne undu, {name}.", "manglish", ("soft",), "how_are_you", CharacterState.WAITING),
    DialogueEntry("sf_how_ml_1", "ശാന്തമായി നിന്റെ അരികിലുണ്ട്, {name}.", "ml", ("soft",), "how_are_you", CharacterState.HAPPY),

    # --- Interactive Check-in Responses ---
    DialogueEntry("rsp_good_en_1", "Yay, love that energy, {name}! Keep riding that warm wave.", "en", ("best_friend", "soft", "strict"), "response_good", CharacterState.CELEBRATING),
    DialogueEntry("rsp_good_mlg_1", "Adipoli! Proud of you, {name}! Aa vibe maintain cheyyam!", "manglish", ("best_friend", "soft", "strict"), "response_good", CharacterState.CELEBRATING),
    DialogueEntry("rsp_good_ml_1", "അടിപൊളി {name}! ആ സന്തോഷം എന്നും നിലനിൽക്കട്ടെ!", "ml", ("best_friend", "soft", "strict"), "response_good", CharacterState.CELEBRATING),

    DialogueEntry("rsp_work_en_1", "Respect! I'll stay quiet and let you flow, {name}.", "en", ("best_friend", "soft", "strict"), "response_working", CharacterState.WAITING),
    DialogueEntry("rsp_work_mlg_1", "Super focus, {name}! Njan shantham aayi wait cheyyam.", "manglish", ("best_friend", "soft", "strict"), "response_working", CharacterState.WAITING),
    DialogueEntry("rsp_work_ml_1", "ശ്രദ്ധിച്ചു ജോലി ചെയ്യൂ {name}, ഞാൻ നിശ്ശബ്ദമായി കാത്തിരിക്കാം.", "ml", ("best_friend", "soft", "strict"), "response_working", CharacterState.WAITING),

    DialogueEntry("rsp_tired_en_1", "Rest edukkunnath lazy aayath kondalla, {name}. Water + a quiet break first.", "en", ("best_friend", "soft", "strict"), "response_tired", CharacterState.CONCERNED),
    DialogueEntry("rsp_tired_mlg_1", "Rest edukkunnath lazy aayath kondalla, {name}. Kurachu neram breathe cheyyu.", "manglish", ("best_friend", "soft", "strict"), "response_tired", CharacterState.CONCERNED),
    DialogueEntry("rsp_tired_ml_1", "വിശ്രമിക്കുന്നത് മടിയല്ല {name}. അല്പം വിശ്രമിക്കൂ, ഞാൻ ഇവിടെയുണ്ട്.", "ml", ("best_friend", "soft", "strict"), "response_tired", CharacterState.CONCERNED),

    DialogueEntry("rsp_later_en_1", "Got it, {name}! I'll step back quietly — click me whenever you want to chat.", "en", ("best_friend", "soft", "strict"), "response_later", CharacterState.WAITING),
    DialogueEntry("rsp_later_mlg_1", "Sheri {name}! Pinne samsarikam. Good luck!", "manglish", ("best_friend", "soft", "strict"), "response_later", CharacterState.WAVING),
    DialogueEntry("rsp_later_ml_1", "ശരി {name}! പിന്നീട് സംസാരിക്കാം.", "ml", ("best_friend", "soft", "strict"), "response_later", CharacterState.WAVING),

    # --- Quiet acknowledgement ---
    DialogueEntry("quiet_en_1", "Shh mode ON for a while, {name}. I'll be right here when you need me.", "en", ("best_friend", "soft", "strict", "silent_focus"), "quiet_ack", CharacterState.SLEEPING),
    DialogueEntry("quiet_mlg_1", "Okay {name}, kurachu neram silent mode! Njan ivide undakum.", "manglish", ("best_friend", "soft", "strict", "silent_focus"), "quiet_ack", CharacterState.SLEEPING),
    DialogueEntry("quiet_ml_1", "ശരി {name}, കുറച്ചുനേരം ഞാൻ നിശ്ശബ്ദമായിരിക്കാം.", "ml", ("best_friend", "soft", "strict", "silent_focus"), "quiet_ack", CharacterState.SLEEPING),
)


class DialogueProvider(Protocol):
    """Extension interface for future local AI (e.g. Ollama) dialogue providers."""

    def select_message(
        self,
        *,
        category: str,
        display_name: str,
        personality: str,
        language: str,
        hour: int | None = None,
        include_options: bool = False,
    ) -> DialogueMessage: ...


def _time_band_for_hour(hour: int | None) -> str:
    if hour is None:
        return "any"
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 22:
        return "evening"
    return "night"


class LocalDialogueService:
    """Selects varied local dialogue templates while avoiding recent repeats."""

    def __init__(
        self,
        *,
        library: tuple[DialogueEntry, ...] = DIALOGUE_LIBRARY,
        get_recent_keys: Callable[[int], list[str]] | None = None,
        record_key: Callable[[DialogueMessage], None] | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.library = library
        self._get_recent_keys = get_recent_keys or (lambda _limit: [])
        self._record_key = record_key or (lambda _msg: None)
        self._rng = rng or random.Random()

    def select_message(
        self,
        *,
        category: str,
        display_name: str,
        personality: str = "best_friend",
        language: str = "mixed",
        hour: int | None = None,
        include_options: bool = False,
        record: bool = True,
    ) -> DialogueMessage:
        effective_personality = "best_friend" if personality == "silent_focus" else personality
        time_band = _time_band_for_hour(hour)

        def _lang_match(entry: DialogueEntry) -> bool:
            if language == "mixed":
                return True
            return entry.language == language

        candidates = [
            e
            for e in self.library
            if e.category == category
            and effective_personality in e.personalities
            and _lang_match(e)
            and (e.time_band == "any" or e.time_band == time_band)
        ]
        # Relax time band if specific band had no matches.
        if not candidates:
            candidates = [
                e
                for e in self.library
                if e.category == category
                and effective_personality in e.personalities
                and _lang_match(e)
            ]
        # Relax personality if language+category combo is narrow.
        if not candidates:
            candidates = [
                e for e in self.library if e.category == category and _lang_match(e)
            ]
        # Final fallback: any message in this category.
        if not candidates:
            candidates = [e for e in self.library if e.category == category]
        if not candidates:
            candidates = list(self.library[:1])

        recent = set(self._get_recent_keys(18))
        fresh = [e for e in candidates if e.key not in recent]
        pool = fresh if fresh else candidates
        chosen = self._rng.choice(pool)

        options = DEFAULT_CHECKIN_OPTIONS if include_options else ()
        message = DialogueMessage(
            key=chosen.key,
            text=chosen.text.format(name=display_name),
            language=chosen.language,
            personality=personality,
            emotion=chosen.emotion,
            options=options,
        )
        if record:
            self._record_key(message)
        return message

    def response_for_option(
        self,
        option_id: str,
        *,
        display_name: str,
        personality: str,
        language: str,
    ) -> DialogueMessage:
        category = {
            "good": "response_good",
            "working": "response_working",
            "tired": "response_tired",
            "later": "response_later",
        }.get(option_id, "talk")
        return self.select_message(
            category=category,
            display_name=display_name,
            personality=personality,
            language=language,
            include_options=False,
        )
