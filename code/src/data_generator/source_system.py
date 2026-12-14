"""Simulated card issuer: what its source systems record, and when.

The simulation produces every version of each customer, every card transaction
and the fraud label of each transaction once it is confirmed. It is
deterministic: the merchants, the history of each customer and the
transactions of each day draw from their own seeded generators, so a period
comes out the same whenever, and with whatever range, it is generated. That
lets the generator deliver new data run after run without keeping any state.

Behavior follows the usual patterns of card fraud: legitimate spending at a
customer's usual merchants during the day, and fraud as short episodes on a
compromised card (card testing followed by large online purchases, cloned cards
used abroad, account takeovers) that end when the fraud is detected. From
`drift_start` the payment mix shifts and a new fraud pattern appears, so that a
model trained on earlier data degrades.
"""

import bisect
import hashlib
import math
import random
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from itertools import accumulate


###############################################################################
# Parameters
###############################################################################


# Instant of the initial load, which anchors the whole timeline and moves forward
# one year at a time. The initial load holds the two previous years, to train the
# model; afterwards the source delivers the first three quarters of the year, to
# score and monitor it, with a drift from March on.
INITIAL_LOAD_AT = datetime(2027, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class SimulationConfig:
    """Size and timeline of the simulated issuer.

    The defaults give about 3 million transactions over 33 months.
    """

    seed: int = 42
    # First day with transactions; earlier customers bring their history.
    history_start: datetime = INITIAL_LOAD_AT.replace(year=INITIAL_LOAD_AT.year - 2)
    # From this instant the payment mix shifts and a new fraud pattern appears.
    drift_start: datetime = INITIAL_LOAD_AT.replace(month=3)
    # The source records nothing from this instant on.
    end: datetime = INITIAL_LOAD_AT.replace(month=10)
    initial_customers: int = 5_000
    new_customers_per_day: float = 3.0
    merchants_per_country: int = 400
    # Average transactions per active customer and day.
    mean_daily_transactions: float = 0.6
    # Probability that an average customer's card is compromised on a given day.
    daily_compromise_probability: float = 0.0008


# Maximum time between a transaction and its label (data contract).
LABEL_MAX_DELAY = timedelta(days=60)

# Longest fraud episode; together with `LABEL_MAX_DELAY` it bounds how far
# back a record delivered today can come from.
MAX_EPISODE_LENGTH = timedelta(days=3)

# Legitimate transactions are confirmed once the dispute window of their
# statement closes without a claim.
LEGITIMATE_LABEL_DELAY = (timedelta(days=45), timedelta(days=59))

# Share of transactions whose investigation never concludes, so they get no
# label.
UNLABELED_SHARE = 0.02

# The issuer bills every card in its own currency.
BILLING_CURRENCY = "USD"


###############################################################################
# Domains
###############################################################################

# Home countries of the customers, with their weight and ISO 3166-2 regions.
HOME_COUNTRIES = {
    "US": (
        70,
        [
            "US-CA",
            "US-TX",
            "US-FL",
            "US-NY",
            "US-PA",
            "US-IL",
            "US-OH",
            "US-GA",
            "US-NC",
            "US-MI",
            "US-WA",
            "US-AZ",
            "US-MA",
            "US-CO",
        ],
    ),
    "CA": (6, ["CA-ON", "CA-QC", "CA-BC", "CA-AB"]),
    "GB": (6, ["GB-ENG", "GB-SCT", "GB-WLS", "GB-NIR"]),
    "DE": (4, ["DE-BY", "DE-NW", "DE-BE", "DE-HE"]),
    "FR": (4, ["FR-IDF", "FR-ARA", "FR-PAC", "FR-OCC"]),
    "ES": (4, ["ES-MD", "ES-CT", "ES-AN", "ES-VC"]),
    "MX": (3, ["MX-CMX", "MX-JAL", "MX-NLE"]),
    "BR": (3, ["BR-SP", "BR-RJ", "BR-MG"]),
}

# Countries with merchants but no customers: travel and fraud abroad.
OTHER_COUNTRIES = [
    "IT",
    "PT",
    "NL",
    "IE",
    "JP",
    "AU",
    "AE",
    "TR",
    "TH",
    "ZA",
    "IN",
    "SG",
    "PL",
    "RO",
    "NG",
    "PH",
    "CO",
    "AR",
    "CN",
    "HK",
]

MERCHANT_COUNTRIES = list(HOME_COUNTRIES) + OTHER_COUNTRIES


@dataclass(frozen=True)
class Category:
    """Merchant category: ISO 18245 codes, amounts and how it is paid."""

    mcc_codes: tuple[str, ...]
    weight: float
    median_amount: float
    amount_spread: float
    # Share of its merchants that sell online rather than in person.
    online_share: float


CATEGORIES = {
    "grocery": Category(("5411", "5422", "5499"), 22, 45, 0.7, 0.05),
    "restaurant": Category(("5812", "5813", "5814"), 18, 28, 0.6, 0.10),
    "fuel": Category(("5541", "5542"), 9, 50, 0.4, 0.0),
    "travel": Category(("4511", "7011", "4111", "4121"), 5, 180, 1.0, 0.60),
    "ecommerce": Category(("5964", "5969", "5999", "5942"), 14, 55, 0.9, 1.0),
    "electronics": Category(("5732", "5734", "5045"), 4, 160, 0.9, 0.40),
    "healthcare": Category(("8011", "8062", "5912"), 5, 60, 0.8, 0.05),
    "entertainment": Category(("7832", "7922", "7996", "5815"), 7, 35, 0.8, 0.40),
    "utilities": Category(("4900", "4814", "4899"), 5, 95, 0.5, 0.70),
    "atm_withdrawal": Category(("6011",), 6, 120, 0.6, 0.0),
    "money_transfer": Category(("4829",), 5, 250, 1.0, 1.0),
}

INCOME_BRACKETS = ["<25k", "25k-50k", "50k-75k", "75k-100k", "100k-150k", ">150k"]
GENDERS = ["M", "F", "O"]
CUSTOMER_SEGMENTS = ["standard", "premium", "vip", "student", "business"]
CARD_TYPES = ["visa", "mastercard", "amex", "discover"]
PREFERRED_CHANNELS = ["online", "contactless", "pos", "atm", "swipe"]
THREE_DS_RESULTS = ["success", "failed", "not_attempted", "bypass"]

LOW_INCOME_OCCUPATIONS = [
    "driver",
    "clerk",
    "sales_rep",
    "nurse",
    "teacher",
    "unemployed",
    "self_employed",
]
HIGH_INCOME_OCCUPATIONS = [
    "engineer",
    "manager",
    "lawyer",
    "doctor",
    "analyst",
    "accountant",
    "self_employed",
]

# Spending and fraud exposure by income bracket, in the order of
# `INCOME_BRACKETS`: spending grows with income, and higher incomes have
# better protected cards.
SPENDING_BY_INCOME = [0.70, 0.85, 1.00, 1.15, 1.35, 1.60]
FRAUD_EXPOSURE_BY_INCOME = [1.35, 1.35, 1.00, 1.00, 0.75, 0.75]

# Relative weight of each hour of the day, in UTC.
LEGITIMATE_HOURS = [
    1,
    1,
    1,
    1,
    1,
    2,
    4,
    6,
    7,
    8,
    8,
    7,
    8,
    8,
    8,
    8,
    7,
    7,
    7,
    6,
    5,
    4,
    3,
    2,
]
FRAUD_HOURS = [6, 7, 7, 6, 5, 4, 3, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 5, 5, 6, 6]

# Relative transaction volume by weekday, Monday first.
WEEKDAY_VOLUME = [0.95, 0.95, 1.0, 1.0, 1.1, 1.15, 0.9]


###############################################################################
# Records
###############################################################################


@dataclass(frozen=True)
class CustomerVersion:
    """A customer as recorded from `customer_updated_at` on."""

    fields: dict


@dataclass(frozen=True)
class TransactionRecord:
    """A transaction and, if it is ever confirmed, its label."""

    transaction: dict
    label: dict | None


###############################################################################
# Helpers
###############################################################################


def _rng(config: SimulationConfig, *key: object) -> random.Random:
    """Returns a generator that depends only on the seed and `key`."""
    return random.Random(":".join(map(str, (config.seed, *key))))


def _stable_id(prefix: str, *key: object) -> str:
    """Returns an identifier that depends only on `key`."""
    digest = hashlib.blake2b(":".join(map(str, key)).encode(), digest_size=6)
    return prefix + digest.hexdigest().upper()


def _poisson(rng: random.Random, mean: float) -> int:
    """Draws a Poisson count; large means use the normal approximation."""
    if mean > 30:
        return max(0, round(rng.gauss(mean, math.sqrt(mean))))
    limit, count, product = math.exp(-mean), 0, rng.random()
    while product > limit:
        count += 1
        product *= rng.random()
    return count


def _pick(rng: random.Random, options: Sequence, weights: Sequence[float]):
    return rng.choices(options, weights)[0]


def _years_between(start: date, end: date) -> int:
    """Returns the age in full years on `end` of someone born on `start`."""
    return end.year - start.year - ((end.month, end.day) < (start.month, start.day))


def _years_since(config: SimulationConfig, instant: datetime) -> float:
    return (instant - config.history_start).days / 365.25


###############################################################################
# Merchants
###############################################################################


@dataclass(frozen=True)
class Merchant:
    """A merchant: where, what it sells and whether it sells online."""

    merchant_id: str
    country: str
    category: str
    mcc_code: str
    is_online: bool


def build_merchants(config: SimulationConfig) -> dict[tuple[str, str], list[Merchant]]:
    """Builds the merchants of every country, grouped by country and category.

    Countries without customers get a tenth of the merchants of the others.
    """
    rng = _rng(config, "merchants")
    total_weight = sum(category.weight for category in CATEGORIES.values())
    merchants = {}
    for country in MERCHANT_COUNTRIES:
        size = config.merchants_per_country
        if country not in HOME_COUNTRIES:
            size //= 10
        for name, category in CATEGORIES.items():
            count = max(3, round(size * category.weight / total_weight))
            merchants[country, name] = [
                Merchant(
                    merchant_id=_stable_id("M", config.seed, country, name, index),
                    country=country,
                    category=name,
                    mcc_code=rng.choice(category.mcc_codes),
                    is_online=rng.random() < category.online_share,
                )
                for index in range(count)
            ]
    return merchants


def _pick_merchant(
    rng: random.Random,
    merchants: dict[tuple[str, str], list[Merchant]],
    country: str,
    categories: Sequence[str] | None = None,
) -> Merchant:
    """Picks a merchant of `country`, by category weight."""
    names = categories or list(CATEGORIES)
    name = _pick(rng, names, [CATEGORIES[name].weight for name in names])
    return rng.choice(merchants[country, name])


###############################################################################
# Customers
###############################################################################


@dataclass
class Customer:
    """A customer: its recorded versions and how it behaves."""

    customer_id: str
    joined_at: datetime
    country: str
    income_index: int
    preferred_channel: str
    # Average transactions per day and relative exposure to fraud.
    activity: float
    fraud_exposure: float
    usual_merchants: list[Merchant]
    versions: list[CustomerVersion]
    # Instants at which the customer closes or reopens its account, in order;
    # the account is active between an even and the next odd position.
    status_changes: list[datetime]

    def is_active(self, instant: datetime) -> bool:
        """Tells whether the account is open at `instant`."""
        return bisect.bisect_right(self.status_changes, instant) % 2 == 1


def _initial_profile(rng: random.Random, joined_at: datetime) -> dict:
    """Draws the profile of a customer when it joins."""
    age = round(min(85, max(18, rng.gauss(42, 15))))
    birth_date = joined_at.date() - timedelta(days=age * 365 + rng.randrange(365))
    age = _years_between(birth_date, joined_at.date())

    if age < 25:
        income_weights = [45, 35, 13, 5, 2, 0]
    elif age < 35:
        income_weights = [15, 30, 27, 15, 9, 4]
    elif age < 55:
        income_weights = [10, 22, 25, 20, 15, 8]
    elif age < 67:
        income_weights = [12, 25, 25, 18, 13, 7]
    else:
        income_weights = [25, 35, 20, 10, 7, 3]
    income_index = _pick(rng, range(len(INCOME_BRACKETS)), income_weights)

    if age < 23 and rng.random() < 0.6:
        occupation = "student"
    elif age >= 67 and rng.random() < 0.85:
        occupation = "retired"
    elif income_index >= 3:
        occupation = rng.choice(HIGH_INCOME_OCCUPATIONS)
    else:
        occupation = rng.choice(LOW_INCOME_OCCUPATIONS)

    if occupation == "student" and rng.random() < 0.9:
        segment = "student"
    elif occupation == "self_employed" and rng.random() < 0.4:
        segment = "business"
    elif income_index == 5 and rng.random() < 0.3:
        segment = "vip"
    elif income_index >= 3 and rng.random() < 0.35:
        segment = "premium"
    else:
        segment = "standard"

    if segment in ("premium", "vip"):
        card_weights = [35, 25, 35, 5]
    else:
        card_weights = [55, 35, 5, 5]

    if age < 35:
        channel_weights = [35, 35, 20, 5, 5]
    elif age < 65:
        channel_weights = [25, 25, 35, 8, 7]
    else:
        channel_weights = [8, 10, 45, 15, 22]

    two_fa_probability = 0.75 if age < 40 else 0.55 if age < 65 else 0.30
    country = _pick(rng, list(HOME_COUNTRIES), [w for w, _ in HOME_COUNTRIES.values()])

    return {
        "birth_date": birth_date,
        "gender": _pick(rng, GENDERS, [52, 46, 2]),
        "income_bracket": INCOME_BRACKETS[income_index],
        "country": country,
        "state_region": rng.choice(HOME_COUNTRIES[country][1]),
        "city_tier": _pick(rng, [1, 2, 3], [45, 35, 20]),
        "occupation": occupation,
        "customer_segment": segment,
        "card_type": _pick(rng, CARD_TYPES, card_weights),
        "credit_score": round(
            min(
                850,
                max(300, 600 + 32 * income_index + 0.8 * (age - 30) + rng.gauss(0, 55)),
            )
        ),
        "num_cards_issued": _pick(rng, [1, 2, 3, 4], [55, 30, 10, 5]),
        "two_fa_enabled": rng.random() < two_fa_probability + 0.05 * income_index,
        "paperless_billing": rng.random() < (0.85 if age < 40 else 0.55),
        "email_verified": rng.random() < 0.9,
        "phone_verified": rng.random() < 0.8,
        "preferred_channel": _pick(rng, PREFERRED_CHANNELS, channel_weights),
        "loyalty_points_balance": round(max(0, rng.gauss(4000, 3500))),
    }


def _version(
    customer_id: str,
    joined_at: datetime,
    profile: dict,
    updated_at: datetime,
    closed_at: datetime | None,
) -> CustomerVersion:
    """Builds the contract fields of a customer version."""
    fields = {
        "customer_id": customer_id,
        "customer_updated_at": updated_at,
        "customer_closed_at": closed_at,
        "age": _years_between(profile["birth_date"], updated_at.date()),
    }
    fields |= {key: value for key, value in profile.items() if key != "birth_date"}
    fields["join_date"] = joined_at.date()
    return CustomerVersion(fields)


def _apply_change(rng: random.Random, profile: dict, age: int) -> None:
    """Applies a random change of the kind a customer record goes through."""
    change = _pick(
        rng,
        [
            "credit_score",
            "segment",
            "card",
            "two_fa",
            "channel",
            "address",
            "occupation",
        ],
        [30, 6, 8, 8, 8, 6, 5],
    )
    if change == "credit_score":
        profile["credit_score"] = round(
            min(850, max(300, profile["credit_score"] + rng.gauss(0, 25)))
        )
    elif change == "segment":
        profile["customer_segment"] = rng.choice(CUSTOMER_SEGMENTS)
    elif change == "card":
        profile["num_cards_issued"] += 1
    elif change == "two_fa":
        profile["two_fa_enabled"] = True
    elif change == "channel":
        profile["preferred_channel"] = rng.choice(PREFERRED_CHANNELS)
    elif change == "address":
        profile["state_region"] = rng.choice(HOME_COUNTRIES[profile["country"]][1])
        profile["city_tier"] = _pick(rng, [1, 2, 3], [45, 35, 20])
    elif age >= 63:
        profile["occupation"] = "retired"
    else:
        profile["occupation"] = rng.choice(
            LOW_INCOME_OCCUPATIONS + HIGH_INCOME_OCCUPATIONS
        )
    # Every change also reflects the points earned and spent since the last one.
    profile["loyalty_points_balance"] = round(
        max(0, profile["loyalty_points_balance"] + rng.gauss(400, 1500))
    )


def _birthday(birth_date: date, year: int) -> date:
    """Returns the birthday in `year`; February 29 falls on March 1 otherwise."""
    try:
        return birth_date.replace(year=year)
    except ValueError:
        return date(year, 3, 1)


def _build_customer(
    config: SimulationConfig,
    key: object,
    joined_at: datetime,
    merchants: dict[tuple[str, str], list[Merchant]],
    until: datetime,
) -> Customer:
    """Builds a customer and its versions up to `until`.

    Versions come from changes at random intervals, closures and reopenings,
    and one per birthday, since the record stores the age. The history draws
    from its own generator, so a later `until` only adds versions.
    """
    customer_id = _stable_id("C", config.seed, key)
    rng = _rng(config, "customer", key)
    profile = _initial_profile(rng, joined_at)
    income_index = INCOME_BRACKETS.index(profile["income_bracket"])
    age = _years_between(profile["birth_date"], joined_at.date())
    age_exposure = 1.2 if age < 25 else 1.0 if age < 55 else 1.4 if age < 67 else 1.9
    customer = Customer(
        customer_id=customer_id,
        joined_at=joined_at,
        country=profile["country"],
        income_index=income_index,
        preferred_channel=profile["preferred_channel"],
        activity=config.mean_daily_transactions
        * SPENDING_BY_INCOME[income_index]
        * rng.lognormvariate(-0.18, 0.6),
        fraud_exposure=age_exposure
        * FRAUD_EXPOSURE_BY_INCOME[income_index]
        * (0.75 if profile["two_fa_enabled"] else 1.25)
        * rng.lognormvariate(-0.125, 0.5),
        usual_merchants=[
            _pick_merchant(rng, merchants, profile["country"])
            for _ in range(rng.randint(8, 20))
        ],
        versions=[_version(customer_id, joined_at, profile, joined_at, None)],
        status_changes=[joined_at],
    )

    history = _rng(config, "customer_history", key)
    closed_at = None
    next_change = joined_at + timedelta(days=history.expovariate(1 / 200))
    birthday_offset = timedelta(minutes=history.randrange(24 * 60))

    def next_birthday(after: datetime) -> datetime:
        for year in (after.year, after.year + 1):
            day = _birthday(profile["birth_date"], year)
            instant = datetime.combine(day, time(), timezone.utc) + birthday_offset
            if instant > after:
                return instant
        raise AssertionError("A birthday always falls within two years")

    birthday = next_birthday(joined_at)
    while min(next_change, birthday) <= until:
        if birthday < next_change:
            instant = birthday
            birthday = next_birthday(birthday)
            if closed_at is not None:
                continue
        else:
            instant = next_change
            next_change += timedelta(days=history.expovariate(1 / 200))
            if closed_at is not None:
                # A closed account is reopened or stays closed for good.
                if history.random() >= 0.25:
                    next_change = datetime.max.replace(tzinfo=timezone.utc)
                    continue
                closed_at = None
                customer.status_changes.append(instant)
            elif history.random() < 0.04:
                closed_at = instant
                customer.status_changes.append(instant)
            else:
                age = _years_between(profile["birth_date"], instant.date())
                _apply_change(history, profile, age)
        customer.versions.append(
            _version(customer_id, joined_at, profile, instant, closed_at)
        )
    return customer


def build_customers(
    config: SimulationConfig,
    merchants: dict[tuple[str, str], list[Merchant]],
    until: datetime,
) -> list[Customer]:
    """Builds every customer who joined before `until`, in order of joining.

    The initial customers joined over the eight years before `history_start`;
    new ones join every day after it.
    """
    rng = _rng(config, "initial_customers")
    customers = []
    for index in range(config.initial_customers):
        joined_at = config.history_start - timedelta(
            seconds=rng.randrange(8 * 365 * 24 * 3600)
        )
        customers.append(_build_customer(config, index, joined_at, merchants, until))
    customers.sort(key=lambda customer: customer.joined_at)

    day = config.history_start
    while day < min(until, config.end):
        day_rng = _rng(config, "new_customers", day.date())
        for index in range(_poisson(day_rng, config.new_customers_per_day)):
            joined_at = day + timedelta(seconds=day_rng.randrange(24 * 3600))
            if joined_at < until:
                key = f"{day.date()}:{index}"
                customers.append(
                    _build_customer(config, key, joined_at, merchants, until)
                )
        day += timedelta(days=1)
    return customers


###############################################################################
# Transactions
###############################################################################


def _instant(rng: random.Random, day: datetime, hours: Sequence[float]) -> datetime:
    hour = _pick(rng, range(24), hours)
    return day + timedelta(hours=hour, seconds=rng.randrange(3600))


def _amount(
    rng: random.Random,
    config: SimulationConfig,
    category: str,
    instant: datetime,
    scale: float = 1.0,
) -> float:
    """Draws an amount: lognormal by category, with inflation and drift."""
    if category == "atm_withdrawal":
        return float(20 * max(1, min(40, round(scale * rng.lognormvariate(1.8, 0.6)))))
    spec = CATEGORIES[category]
    amount = spec.median_amount * scale * rng.lognormvariate(0, spec.amount_spread)
    amount *= 1.03 ** _years_since(config, instant)
    if instant >= config.drift_start:
        amount *= 1.08
    return round(min(25_000.0, max(0.5, amount)), 2)


def _online_context(
    rng: random.Random,
    known_device: float,
    matching_ip: float,
    tor_or_vpn: float,
    three_ds_weights: Sequence[float],
    mobile_share: float,
) -> dict:
    """Builds the fields of a card-not-present payment."""
    return {
        "payment_method": "online",
        "device_type": _pick(
            rng,
            ["mobile", "desktop", "unknown"],
            [mobile_share, 0.95 - mobile_share, 0.05],
        ),
        "ip_country_match": rng.random() < matching_ip,
        "device_fingerprint_known": rng.random() < known_device,
        "is_tor_or_vpn": rng.random() < tor_or_vpn,
        "three_ds_result": _pick(rng, THREE_DS_RESULTS, three_ds_weights),
    }


# A card-present payment has no device, IP or 3-D Secure check.
CARD_PRESENT_NULLS = {
    "ip_country_match": None,
    "device_fingerprint_known": None,
    "is_tor_or_vpn": None,
    "three_ds_result": None,
}


def _transaction(
    customer: Customer,
    merchant: Merchant,
    instant: datetime,
    amount: float,
    context: dict,
    transaction_id: str,
) -> dict:
    return {
        "transaction_id": transaction_id,
        "customer_id": customer.customer_id,
        "merchant_id": merchant.merchant_id,
        "transaction_at": instant,
        "amount": amount,
        "currency": BILLING_CURRENCY,
        "mcc_code": merchant.mcc_code,
        "mcc_category": merchant.category,
        "merchant_country": merchant.country,
        "cross_border": merchant.country != customer.country,
    } | context


def _legitimate_context(
    rng: random.Random,
    config: SimulationConfig,
    customer: Customer,
    merchant: Merchant,
    instant: datetime,
) -> dict:
    """Builds how a legitimate payment is made at `merchant`."""
    drifted = instant >= config.drift_start
    if merchant.category == "atm_withdrawal":
        return {"payment_method": "atm", "device_type": "atm"} | CARD_PRESENT_NULLS
    if merchant.is_online:
        return _online_context(
            rng,
            known_device=0.93,
            matching_ip=0.96,
            tor_or_vpn=0.015,
            three_ds_weights=[82, 2, 13, 3],
            mobile_share=0.75 if drifted else 0.6,
        )
    preferred = {"contactless": "contactless", "swipe": "swipe"}.get(
        customer.preferred_channel, "chip"
    )
    contactless = 0.55 if drifted else 0.3
    method = _pick(
        rng,
        [preferred, "contactless", "chip", "manual_entry"],
        [0.5, contactless, 0.5 - contactless + 0.2, 0.005],
    )
    device = "pos_terminal" if rng.random() < 0.97 else "unknown"
    return {"payment_method": method, "device_type": device} | CARD_PRESENT_NULLS


def _legitimate_transaction(
    rng: random.Random,
    config: SimulationConfig,
    customer: Customer,
    merchants: dict[tuple[str, str], list[Merchant]],
    day: datetime,
    transaction_id: str,
) -> dict | None:
    """Draws a legitimate transaction of `customer` on `day`, if it is active.

    Most purchases happen at the customer's usual merchants, some at other
    merchants of its country and a few abroad, when travelling.
    """
    instant = _instant(rng, day, LEGITIMATE_HOURS)
    if instant <= customer.joined_at or not customer.is_active(instant):
        return None
    draw = rng.random()
    if draw < 0.8:
        merchant = rng.choice(customer.usual_merchants)
    elif draw < 0.97:
        merchant = _pick_merchant(rng, merchants, customer.country)
    else:
        country = rng.choice([c for c in MERCHANT_COUNTRIES if c != customer.country])
        merchant = _pick_merchant(rng, merchants, country)
    amount = _amount(
        rng,
        config,
        merchant.category,
        instant,
        SPENDING_BY_INCOME[customer.income_index],
    )
    context = _legitimate_context(rng, config, customer, merchant, instant)
    return _transaction(customer, merchant, instant, amount, context, transaction_id)


def _fraud_episode(
    rng: random.Random,
    config: SimulationConfig,
    customer: Customer,
    merchants: dict[tuple[str, str], list[Merchant]],
    day: datetime,
    next_id: Iterator[str],
) -> list[tuple[dict, datetime]]:
    """Draws the fraudulent transactions on a compromised card.

    The episode stops when the fraud is detected and the card is blocked, or
    after `MAX_EPISODE_LENGTH`. Returns each transaction with the instant its
    fraud is confirmed.
    """
    drifted = day >= config.drift_start
    kinds = ["card_not_present", "cloned_card", "account_takeover"]
    weights = [60, 25, 15]
    if drifted:
        kinds.append("micro_cross_border")
        weights.append(40)
    kind = _pick(rng, kinds, weights)

    start = _instant(rng, day, FRAUD_HOURS)
    if rng.random() < 0.15:
        detected_at = start + timedelta(minutes=rng.uniform(20, 180))
    else:
        detected_at = start + timedelta(days=min(45.0, rng.gammavariate(2, 3)))
    end = min(detected_at, start + MAX_EPISODE_LENGTH)
    foreign = [c for c in MERCHANT_COUNTRIES if c != customer.country]

    transactions = []
    instant = start
    for step in range(rng.randint(2, 10)):
        if instant >= end:
            break
        if kind == "card_not_present":
            # Card testing with tiny online payments, then large purchases.
            testing = step < 2
            categories = (
                ["ecommerce", "entertainment"]
                if testing
                else ["electronics", "ecommerce", "travel", "money_transfer"]
            )
            country = rng.choice(foreign) if rng.random() < 0.5 else customer.country
            merchant = _pick_merchant(rng, merchants, country, categories)
            amount = (
                round(rng.uniform(0.5, 3.0), 2)
                if testing
                else _amount(rng, config, merchant.category, instant, 3.0)
            )
            context = _online_context(
                rng,
                known_device=0.15,
                matching_ip=0.4,
                tor_or_vpn=0.35,
                three_ds_weights=[15, 20, 45, 20],
                mobile_share=0.5,
            )
        elif kind == "cloned_card":
            # A copy of the magnetic stripe used in shops and ATMs, often abroad.
            country = rng.choice(foreign) if rng.random() < 0.6 else customer.country
            merchant = _pick_merchant(
                rng, merchants, country, ["atm_withdrawal", "electronics", "fuel"]
            )
            amount = _amount(rng, config, merchant.category, instant, 2.5)
            if merchant.category == "atm_withdrawal":
                context = {"payment_method": "atm", "device_type": "atm"}
            else:
                context = {
                    "payment_method": _pick(rng, ["swipe", "manual_entry"], [80, 20]),
                    "device_type": "pos_terminal",
                }
            context |= CARD_PRESENT_NULLS
        elif kind == "account_takeover":
            # Transfers from the customer's own account on a new device.
            merchant = _pick_merchant(
                rng, merchants, customer.country, ["money_transfer"]
            )
            amount = _amount(rng, config, merchant.category, instant, 4.0)
            context = _online_context(
                rng,
                known_device=0.1,
                matching_ip=0.6,
                tor_or_vpn=0.25,
                three_ds_weights=[40, 15, 35, 10],
                mobile_share=0.8,
            )
        else:
            # Small online payments abroad that look legitimate.
            merchant = _pick_merchant(
                rng, merchants, rng.choice(foreign), ["ecommerce", "entertainment"]
            )
            amount = round(rng.uniform(5.0, 30.0), 2)
            context = _online_context(
                rng,
                known_device=0.85,
                matching_ip=0.9,
                tor_or_vpn=0.03,
                three_ds_weights=[80, 3, 14, 3],
                mobile_share=0.7,
            )
        if customer.is_active(instant):
            transaction = _transaction(
                customer, merchant, instant, amount, context, next(next_id)
            )
            transactions.append((transaction, detected_at))
        instant += timedelta(minutes=rng.expovariate(1 / 90))
    return transactions


def _label(
    rng: random.Random,
    transaction: dict,
    is_fraud: bool,
    confirmed_at: datetime | None = None,
) -> dict | None:
    """Builds the label of a transaction, or `None` if it is never confirmed."""
    if rng.random() < UNLABELED_SHARE:
        return None
    transaction_at = transaction["transaction_at"]
    if confirmed_at is None:
        low, high = LEGITIMATE_LABEL_DELAY
        confirmed_at = transaction_at + timedelta(
            seconds=rng.uniform(low.total_seconds(), high.total_seconds())
        )
    # The fraud team reviews each transaction of the episode after detection.
    available_at = max(confirmed_at, transaction_at) + timedelta(
        minutes=rng.uniform(5, 360)
    )
    available_at = min(available_at, transaction_at + LABEL_MAX_DELAY)
    return {
        "transaction_id": transaction["transaction_id"],
        "is_fraud": is_fraud,
        "label_available_at": available_at,
    }


def _fraud_multiplier(config: SimulationConfig, day: datetime) -> float:
    """Seasonality, growth and drift of the fraud rate."""
    multiplier = 1 + 0.15 * _years_since(config, day)
    if day.month in (11, 12):
        multiplier *= 1.25
    if day >= config.drift_start:
        multiplier *= 1.3
    return multiplier


def generate_transactions(
    config: SimulationConfig,
    customers: Sequence[Customer],
    merchants: dict[tuple[str, str], list[Merchant]],
    day: datetime,
) -> list[TransactionRecord]:
    """Generates the transactions that start on `day`, with their labels.

    `customers` must include every customer who joined before the end of the
    day. A fraud episode that starts on `day` belongs to it, even if some of
    its transactions fall on the following days, up to the end of the
    simulation.
    """
    if day >= config.end:
        return []
    rng = _rng(config, "transactions", day.date())
    day_end = day + timedelta(days=1)
    eligible = [
        customer
        for customer in customers
        if customer.joined_at < day_end
        and (customer.is_active(day) or customer.is_active(day_end))
    ]
    if not eligible:
        return []

    ids = (_stable_id("T", config.seed, day.date(), n) for n in range(10**9))
    seasonality = 1 + 0.15 * math.cos(
        2 * math.pi * (day.timetuple().tm_yday - 350) / 365
    )
    expected = (
        sum(customer.activity for customer in eligible)
        * seasonality
        * WEEKDAY_VOLUME[day.weekday()]
    )
    cumulative = list(accumulate(customer.activity for customer in eligible))

    records = []
    for customer in rng.choices(
        eligible, cum_weights=cumulative, k=_poisson(rng, expected)
    ):
        transaction = _legitimate_transaction(
            rng, config, customer, merchants, day, next(ids)
        )
        if transaction is not None:
            label = _label(rng, transaction, is_fraud=False)
            records.append(TransactionRecord(transaction, label))

    compromise = config.daily_compromise_probability * _fraud_multiplier(config, day)
    for customer in eligible:
        if rng.random() < compromise * customer.fraud_exposure:
            for transaction, detected_at in _fraud_episode(
                rng, config, customer, merchants, day, ids
            ):
                if transaction["transaction_at"] >= config.end:
                    break
                label = _label(
                    rng, transaction, is_fraud=True, confirmed_at=detected_at
                )
                records.append(TransactionRecord(transaction, label))
    return records
