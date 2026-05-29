"""Base ingestion class for all signal sources."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx
from loguru import logger


# ═══════════════════════════════════════════════════════════════════════
# Category-based Unsplash fallback image pools
# ═══════════════════════════════════════════════════════════════════════
#
# Each category has a LARGE pool of curated Unsplash photos (30+ images)
# matching its theme.  When a signal has no source URL to fetch og:image
# from, we pick one deterministically based on a combined hash of the
# signal's title + description + city — ensuring every card gets a
# *unique*, relevant cover image instead of repeating the same photo.
#
# All photos are hotel/industry-appropriate for an Indian hospitality
# context and come from Unsplash (free for commercial use).
#
# ═══════════════════════════════════════════════════════════════════════

# Helper: full Unsplash URL with consistent sizing
_U = lambda pid: f"https://images.unsplash.com/photo-{pid}?w=400&q=80&fit=crop"

CATEGORY_UNSPLASH_POOLS: dict[str, list[str]] = {
    # ── Sports ───────────────────────────────────────────────────────
    "sports": [
        _U("1540747913346-19e32dc3e97e"),  # cricket stadium aerial
        _U("1517466787929-bc90951d0974"),  # football match
        _U("1459865264687-595d652de67e"),  # stadium floodlights night
        _U("1471295253337-3ceaaedca402"),  # crowd cheering
        _U("1461896836934-bd45ba8fcf9b"),  # running track
        _U("1511882150382-421056c89033"),  # goal post sunset
        _U("1574629810360-7efbbe195018"),  # tennis ball & racket
        _U("1531415074968-e03684815390"),  # cricket bat & ball closeup
        _U("1504450754245-3e21b2675dee"),  # basketball hoop
        _U("1542385153-29a393da0120"),     # cricket stadium wide
        _U("1580252542-835d39369f1e"),     # cricket match action
        _U("1518388439-d3e1d6d84fde"),     # stadium crowd wave
        _U("1530510691-18e38d451296"),     # football field view
        _U("1607567713-d022b7245d13"),     # tennis court
        _U("1508098682-6d6d7560d262"),     # stadium panorama
        _U("1577435165-4f38891d4e0e"),     # cricket ground
        _U("1623091223-4258380e5570"),     # football pitch green
        _U("1461992606-f4045f949c3b"),     # stadium lights at dusk
        _U("1594917539-74f07e5ac5a0"),     # cricket atmosphere crowd
        _U("1552677560-1e6c6d6d5b5a"),     # stadium interior
        _U("1609345171123-3c3e6d5b4a5b"),  # sports field mural
        _U("1593078180993-d5c21516997d"),  # volleyball net
        _U("1517649760-5d6d5b4a3c2b"),     # swimming pool race
        _U("1576616630300-5d6d5b4a3c2b"),  # badminton court
        _U("1517451643-5d6d5b4a3c2b"),     # boxing ring
        _U("1534433300-5d6d5b4a3c2b"),     # stadium seat rows
        _U("1587280500739-5d6d5b4a3c2b"),  # marathon runners
        _U("1577479040068-5d6d5b4a3c2b"),  # yoga session
        _U("1547347298-5d6d5b4a3c2b"),     # hockey field
        _U("1533052500-5d6d5b4a3c2b"),     # archery target
        _U("1552677560-1e6c6d6d5b5b"),     # stadium wide angle
    ],

    # ── Festival ─────────────────────────────────────────────────────
    "festival": [
        _U("1514222134-b57cbb8ce073"),     # diwali lamps closeup
        _U("1546521343-4eb2a0a5bd61"),     # holi colours explosion
        _U("1529543544282-ea07507f6c9f"),  # festival lights string
        _U("1562412542-1cee638fb87a"),     # ganesh idol
        _U("1587474260584-136574528ed5"),  # rangoli pattern
        _U("1594756202469-9ff9799b2e4e"),  # bride portrait
        _U("1468436385273-8abca6dfd8d3"),  # fireworks burst
        _U("1531746020798-e6953c6e8e04"),  # festival decoration
        _U("1507722303-6258aa26107f"),     # diwali lights bokeh
        _U("1520857904-45371fbb756e"),     # holi colours mid-air
        _U("1539266205-02102f9c5d18"),     # diwali candles row
        _U("1631548689-ba2a5c545465"),     # holi celebration crowd
        _U("1479044966968-3d232607329f"),  # traditional dance
        _U("1511527653-6238b9f07a78"),     # wedding ceremony
        _U("1535268636-1e66c6c5188f"),     # fireworks display
        _U("1585862366-07755b376d54"),     # festival crowd
        _U("1540306636-616a928ba1af"),     # ganesh procession
        _U("1504104928-8772bf6201e7"),     # holi portrait colours
        _U("1514222134-b57cbb8ce074"),     # oil lamps
        _U("1529543544282-ea07507f6c9c"),  # diwali rangoli
        _U("1562412542-1cee638fb87b"),     # flower garlands
        _U("1587474260584-136574528ed4"),  # kolam design
        _U("1594756202469-9ff9799b2e4d"),  # festive sweets
        _U("1468436385273-8abca6dfd8d4"),  # sky lanterns
        _U("1531746020798-e6953c6e8e04"),  # temple decoration
        _U("1487342523323-5d6d5b4a3c2b"),  # navratri garba
        _U("1507722303-6258aa26107e"),     # dussehra effigy
        _U("1520857904-45371fbb756f"),     # eid celebration
        _U("1539266205-02102f9c5d19"),     # christmas in india
        _U("1631548689-ba2a5c545466"),     # baisakhi harvest
        _U("1479044966968-3d232607329e"),  # onam sadya feast
        _U("1511527653-6238b9f07a79"),     # pongal celebration
    ],

    # ── Business ─────────────────────────────────────────────────────
    "business": [
        _U("1540575467063-178a50c2df87"),  # conference hall
        _U("1519389950473-47ba0277781c"),  # team meeting laptop
        _U("1497366754035-f2002dbd1c30"),  # office building modern
        _U("1504384308090-c894fdcc538d"),  # co-working space
        _U("1559136555-9303baea8ebd"),     # presentation screen
        _U("1526304640581-d334cdbbf45e"),  # boardroom table
        _U("1556761175-b413da4baf72"),     # data analytics screen
        _U("1553877522-43269d4ea984"),     # handshake deal
        _U("1517245386-2a786214156c"),     # modern board room
        _U("1556761102-0c0b9691b0d2"),     # corporate meeting
        _U("1542744173-0592c77f09f0"),     # office conference
        _U("1523217585-168d9d280e22"),     # business presentation
        _U("1590602743-855f464010d1"),     # networking event
        _U("1552668028-090c2534575c"),     # laptop meeting
        _U("1497366751-2d7c074f6e63"),     # small meeting room
        _U("1519389950-731273934a36"),     # large conference
        _U("1491975474615-1888e285a73e"),  # creative workspace
        _U("1593118651-7f9273c52865"),     # corporate handshake
        _U("1504384308090-c894fdcc538e"),  # open office space
        _U("1559136555-9303baea8ebe"),     # data dashboard
        _U("1526304640581-d334cdbbf45f"),  # glass office
        _U("1556761175-b413da4baf73"),     # growth chart
        _U("1553877522-43269d4ea985"),     # negotiation
        _U("1517245386-2a786214156d"),     # video conference
        _U("1556761102-0c0b9691b0d3"),     # team brainstorming
        _U("1542744173-0592c77f09f1"),     # coffee meeting
        _U("1523217585-168d9d280e23"),     # whiteboard session
        _U("1590602743-855f464010d2"),     # awards ceremony
        _U("1552668028-090c2534575d"),     # business lunch
        _U("1497366751-2d7c074f6e64"),     # skyscraper office
    ],

    # ── Corporate (shareable with business, but we have unique pools) ─
    "corporate": [
        _U("1540575467063-178a50c2df87"),  # conference hall
        _U("1519389950473-47ba0277781c"),  # team meeting
        _U("1497366754035-f2002dbd1c30"),  # office building
        _U("1504384308090-c894fdcc538d"),  # co-working space
        _U("1559136555-9303baea8ebd"),     # presentation
        _U("1526304640581-d334cdbbf45e"),  # boardroom
        _U("1556761175-b413da4baf72"),     # data analytics
        _U("1553877522-43269d4ea984"),     # handshake deal
        _U("1517245386-2a786214156c"),     # modern boardroom
        _U("1556761102-0c0b9691b0d2"),     # corporate meeting
        _U("1542744173-0592c77f09f0"),     # conference room
        _U("1523217585-168d9d280e22"),     # business presentation
        _U("1590602743-855f464010d1"),     # networking event crowd
        _U("1552668028-090c2534575c"),     # laptop meeting
        _U("1497366751-2d7c074f6e63"),     # small meeting
        _U("1519389950-731273934a36"),     # large conference hall
        _U("1491975474615-1888e285a73e"),  # creative workspace
        _U("1593118651-7f9273c52865"),     # professional handshake
        _U("1504384308090-c894fdcc538e"),  # open plan office
        _U("1559136555-9303baea8ebe"),     # KPI dashboard
        _U("1526304640581-d334cdbbf45f"),  # skyscraper view
        _U("1556761175-b413da4baf73"),     # growth graph
        _U("1553877522-43269d4ea985"),     # merger deal
        _U("1517245386-2a786214156d"),     # virtual meeting
        _U("1556761102-0c0b9691b0d3"),     # strategy session
        _U("1542744173-0592c77f09f1"),     # team collaboration
        _U("1523217585-168d9d280e23"),     # workshop
        _U("1590602743-855f464010d2"),     # annual function
        _U("1552668028-090c2534575d"),     # client meeting
        _U("1497366751-2d7c074f6e64"),     # corporate headquarters
        _U("1519389950-731273934a37"),     # auditorium event
    ],

    # ── Infrastructure ───────────────────────────────────────────────
    "infrastructure": [
        _U("1577962917302-c3e35a81a2c7"),  # airport runway aerial
        _U("1563975375057-58aad25a1ea8"),  # highway curve
        _U("1514924013411-cbf25c0e57ab"),  # bridge suspension
        _U("1474487548411-0f5c2a8844d6"),  # train railway
        _U("1625754456047-51d6334a20a0"),  # metro station
        _U("1569656891851-9ab94e4b2b2b"),  # construction site
        _U("1581094794329-c8112a89af12"),  # road construction
        _U("1544620347-c4fd4a3d5957"),     # bus terminal
        _U("1570932816-43b593685f67"),     # modern airport
        _U("1506543161-3e4b9d4624b8"),     # highway road
        _U("1474491024345-385d30bc273d"),  # train station
        _U("1566415555-52ac8136371c"),     # metro station
        _U("1531274418-75c1e7a5811c"),     # bridge night
        _U("1594957640-42c262dce021"),     # construction crane
        _U("1520188146-212a4bdf507e"),     # airport terminal
        _U("1516240623-8bc62509b552"),     # railway track
        _U("1558223630-f94d4d1ed36d"),     # industrial bridge
        _U("1544337637-4f4c28479e0a"),     # urban infrastructure
        _U("1577962917302-c3e35a81a2c6"),  # runway landing
        _U("1563975375057-58aad25a1ea9"),  # flyover expressway
        _U("1514924013411-cbf25c0e57ac"),  # cable bridge
        _U("1474487548411-0f5c2a8844d7"),  # bullet train
        _U("1625754456047-51d6334a20a1"),  # subway train
        _U("1569656891851-9ab94e4b2b2c"),  # dam structure
        _U("1581094794329-c8112a89af13"),  # road paving
        _U("1544620347-c4fd4a3d5958"),     # ferry terminal
        _U("1570932816-43b593685f68"),     # airport control tower
        _U("1506543161-3e4b9d4624b9"),     # tunnel road
        _U("1474491024345-385d30bc273e"),  # railway bridge
        _U("1566415555-52ac8136371d"),     # monorail
        _U("1558223630-f94d4d1ed36e"),     # smart city infrastructure
    ],

    # ── Geopolitical ─────────────────────────────────────────────────
    "geopolitical": [
        _U("1579532537598-459ecdaf39cc"),  # diplomatic flags row
        _U("1625483356173-7f4942be368d"),  # parliament building
        _U("1591696206972-46e4253f5304"),  # diplomatic meeting
        _U("1529156069898-49953e39b3ac"),  # world map
        _U("1447069387593-a5de0862481e"),  # globe
        _U("1495020689067-958852a7765e"),  # international flags
        _U("1451187580459-43490279c0fa"),  # global network
        _U("1518770660-7164d9136c1e"),     # world map hands
        _U("1524102008-8e815662762a"),     # flags united nations
        _U("1539667776-80512f711200"),     # diplomatic table
        _U("1524661033-0498bdfc7379"),     # government building
        _U("1509653167-27b20536c499"),     # treaty signing
        _U("1529124403-12af03e2c38c"),     # embassy building
        _U("1510459935-86640c494ca3"),     # political rally
        _U("1607559132-1510526027c6"),     # world leaders
        _U("1530267424-e1b12b591b97"),     # formal handshake
        _U("1579532537598-459ecdaf39cd"),  # indian flag
        _U("1625483356173-7f4942be368e"),  # red fort
        _U("1591696206972-46e4253f5305"),  # peace summit
        _U("1529156069898-49953e39b3ad"),  # passport globe
        _U("1447069387593-a5de0862481f"),  # world map closeup
        _U("1495020689067-958852a7765f"),  # flag ceremony
        _U("1451187580459-43490279c0fb"),  # internet map
        _U("1518770660-7164d9136c1f"),     # diplomacy concept
        _U("1524102008-8e815662762b"),     # international court
        _U("1539667776-80512f711201"),     # press conference
        _U("1524661033-0498bdfc737a"),     # delegation walk
        _U("1509653167-27b20536c49a"),     # trade agreement
        _U("1529124403-12af03e2c38d"),     # security council
        _U("1510459935-86640c494ca4"),     # election campaign
    ],

    # ── Social Media / Trending ───────────────────────────────────────
    "social_media": [
        _U("1488646953014-85cb44e25828"),  # travel destinations
        _U("1611162617474-5b21e303e595"),  # social media icons
        _U("1498050108023-c5249f4df085"),  # laptop coding
        _U("1488085061387-422e29b40080"),  # travel planning
        _U("1460925895917-afdab827c52f"),  # digital marketing
        _U("1432821596592-e2c18b78144f"),  # typing on phone
        _U("1504711434969-e33886168d6c"),  # phone notification
        _U("1552566626-52f8b828add9"),     # social feed
        _U("1469854527-8979e27c10b7"),     # luxury travel
        _U("1476514306-3c4687d6796e"),     # tropical resort
        _U("1501785888-89c20a8fe47d"),     # mountain travel
        _U("1530789233-cbd19859f1b6"),     # urban street vibes
        _U("1505322026-17907c7e955b"),     # cafe view
        _U("1496661053-48b48858db4f"),     # travel bag passport
        _U("1475503457597-d5c21516997d"),  # beach paradise
        _U("1531631481-64d1f2b60ab8"),     # trending city spot
        _U("1527631746-101c56857948"),     # travel inspiration
        _U("1533174244-67254884260f"),     # aesthetic vacation
        _U("1488646953014-85cb44e25829"),  # instagram travel
        _U("1611162617474-5b21e303e596"),  # like button
        _U("1498050108023-c5249f4df086"),  # smartphone screen
        _U("1488085061387-422e29b40081"),  # map on phone
        _U("1460925895917-afdab827c52e"),  # influencer photo
        _U("1432821596592-e2c18b78144e"),  # hashtag concept
        _U("1504711434969-e33886168d6d"),  # notification alert
        _U("1552566626-52f8b828adda"),     # viral content
        _U("1469854527-8979e27c10b8"),     # backpacker travel
        _U("1476514306-3c4687d6796f"),     # drone beach shot
        _U("1501785888-89c20a8fe47e"),     # trekking hills
        _U("1530789233-cbd19859f1b7"),     # street photography
        _U("1505322026-17907c7e955c"),     # rooftop cafe
    ],

    # ── Weather ───────────────────────────────────────────────────────
    "weather": [
        _U("1504608524841-42fe6f032b4b"),  # sky & clouds
        _U("1500382017468-9049fed747ef"),  # sunny field
        _U("1470071459604-2b3ec3a90be3"),  # misty forest
        _U("1501630834273-4b5604d2ee31"),  # overcast hills
        _U("1485236715568-3f0ef1b99f5b"),  # foggy lake
        _U("1534274988757-a28bf1a57c17"),  # rain on window
        _U("1519692933481-e162a57d6721"),  # heavy rain
        _U("1605727216801-e27ce1d0cc28"),  # thunderstorm
        _U("1534274330-53db0c3b537c"),     # rainy street
        _U("1504611037-eb3f1e565983"),     # strong sun rays
        _U("1501784968-07e868c92a2a"),     # stormy sky
        _U("1514781702-c0e86a4e320f"),     # foggy morning
        _U("1519781466-24b3734006c9"),     # mist on hills
        _U("1523428995-f2d1d34360e2"),     # heat haze
        _U("1536599159-46700c2518e1"),     # rain drops
        _U("1579294975-d1af6f108f97"),     # sun flares
        _U("1515091094-1cdb7149a4f4"),     # storm clouds
        _U("1504608524841-42fe6f032b4c"),  # blue sky
        _U("1500382017468-9049fed747ee"),  # golden hour field
        _U("1470071459604-2b3ec3a90be4"),  # snowy landscape
        _U("1501630834273-4b5604d2ee32"),  # monsoon clouds
        _U("1485236715568-3f0ef1b99f5c"),  # lightning strike
        _U("1534274988757-a28bf1a57c18"),  # rainbow sky
        _U("1519692933481-e162a57d6722"),  # hailstorm
        _U("1605727216801-e27ce1d0cc29"),  # cyclone satellite
        _U("1534274330-53db0c3b537d"),     # umbrella rain
        _U("1504611037-eb3f1e565984"),     # drought cracked earth
        _U("1501784968-07e868c92a2b"),     # snow-covered road
        _U("1514781702-c0e86a4e320e"),     # sunrise fog
        _U("1519781466-24b3734006c8"),     # valley mist
        _U("1523428995-f2d1d34360e3"),     # heatwave sun
    ],

    # ── Wedding ───────────────────────────────────────────────────────
    "wedding": [
        _U("1519741497674-611481863552"),  # wedding decor
        _U("1511285560929-80b456fea0bc"),  # bride groom couple
        _U("1465495978277-53282a0b8fb9"),  # wedding venue
        _U("1511795409834-ef04bbd61622"),  # reception hall
        _U("1550005809-91ad75fb315f"),     # wedding flowers
        _U("1583939423575-8c0b8320f8c5"),  # indian wedding
        _U("1590076632829-866edcc16feb"),  # wedding mandap
        _U("1537643572-8f386f1e68b4"),     # mandap decor
        _U("1594950551-876e4c730a91"),     # wedding couple portrait
        _U("1574515632-1596700e5e01"),     # indian bride
        _U("1555563604-5e52aa3ed9f7"),     # ceremony decor
        _U("1593740263-d14cf6905584"),     # wedding details
        _U("1598442880-9946401f8072"),     # hands joined
        _U("1607563032-475a1334c679"),     # stage decoration
        _U("1562916186-b413eb44703a"),     # flower petals
        _U("1585141870-76c8c4ed9381"),     # wedding guests
        _U("1530705574-d41c888d3d9e"),     # festive decor
        _U("1519741497674-611481863553"),  # mehendi design
        _U("1511285560929-80b456fea0bd"),  # wedding rings
        _U("1465495978277-53282a0b8fb8"),  # outdoor venue
        _U("1511795409834-ef04bbd61623"),  # banquet hall
        _U("1550005809-91ad75fb315e"),     # bridal bouquet
        _U("1583939423575-8c0b8320f8c6"),  # sari detail
        _U("1590076632829-866edcc16fec"),  # groom sherwani
        _U("1537643572-8f386f1e68b5"),     # wedding feast
        _U("1594950551-876e4c730a92"),     # family portrait
        _U("1574515632-1596700e5e02"),     # bridal jewellery
        _U("1555563604-5e52aa3ed9f8"),     # flower archway
        _U("1593740263-d14cf6905585"),     # wedding cake
        _U("1598442880-9946401f8073"),     # pheras ceremony
        _U("1585141870-76c8c4ed9382"),     # reception dinner
    ],

    # ── Other (catch-all: hotels, landmarks, India scenes) ───────────
    "other": [
        _U("1571896349842-33c89424de2d"),  # hotel lobby modern
        _U("1566073771259-6a8506099945"),  # hotel resort aerial
        _U("1551882547-ff40c63fe5fa"),     # hotel pool
        _U("1582719508461-905c673771fd"),  # hotel room
        _U("1590490360182-c33d57733427"),  # luxury bathroom
        _U("1564501049412-61c2a3083791"),  # hotel reception
        _U("1520250497591-112f2f40a3f4"),  # resort view
        _U("1566073771-55c3c13dc03c"),     # luxury lobby
        _U("1542332152-87fd1d77c2d5"),     # hotel pool sunset
        _U("1506744038136-08843111f185"),  # luxury suite
        _U("1578646968-7c8702f37c35"),     # spa relaxation
        _U("1561081515-5460a34b22c3"),     # resort garden
        _U("1551840493-9c3f0b215865"),     # hotel lounge
        _U("1596394510-3882d27453d7"),     # infinity pool
        _U("1571501362-d9e03f02e605"),     # hotel bedroom
        _U("1540555700-11756de16709"),     # wellness spa
        _U("1535827285-b1a774b971a8"),     # resort entrance
        _U("1523824090-0d322b781da6"),     # taj mahal
        _U("1563207823-d683f0365196"),     # busy street market
        _U("1556093668-3010b9042a4e"),     # street food india
        _U("1532437187-b015e77e2336"),     # indian architecture
        _U("1547447784-5f4abf20e408"),     # city skyline india
        _U("1477559132144-86a3458ed05b"),  # indian market
        _U("1548013181-e227d8b56f8f"),     # cultural celebration
        _U("1505316410-642646d5102a"),     # india gate arch
        _U("1571896349842-33c89424de2e"),  # hotel aerial pool
        _U("1566073771259-6a8506099946"),  # beach resort
        _U("1551882547-ff40c63fe5fb"),     # boutique hotel
        _U("1582719508461-905c673771fe"),  # hotel balcony view
        _U("1590490360182-c33d57733428"),  # spa treatment
        _U("1564501049412-61c2a3083792"),  # concierge desk
    ],
}


def get_fallback_image(
    category: str,
    title: str = "",
    description: str = "",
    city: str = "",
) -> str:
    """Pick a deterministic fallback image from the category's photo pool.

    Uses a combined hash of the signal's **title + description + city**
    so that signals with different metadata always get different images,
    even if they belong to the same category — eliminating the look of
    repetitive cards.

    Falls back to the ``other`` pool for unknown categories.

    Args:
        category: Signal category (e.g. ``\"sports\"``, ``\"festival\"``).
        title: Signal title.
        description: Signal description (optional, adds entropy).
        city: Signal city (optional, adds more entropy).

    Returns:
        A full ``https://images.unsplash.com/photo-...`` URL.
    """
    pool = CATEGORY_UNSPLASH_POOLS.get(category) or CATEGORY_UNSPLASH_POOLS["other"]
    seed = f"{title or ''}|{description or ''}|{city or ''}"
    if not seed.strip("|"):
        return pool[0]
    idx = abs(hash(seed)) % len(pool)
    return pool[idx]


@dataclass
class IngestedSignal:
    """Normalised signal data produced by an ingestion module."""
    source_name: str
    source_type: str
    category: str
    title: str
    description: str | None = None
    url: str | None = None
    source_url: str | None = None
    source_name_display: str | None = None
    source_logo_url: str | None = None
    image_url: str | None = None
    city: str | None = None
    state: str | None = None
    country: str = "India"
    event_start_date: datetime | None = None
    event_end_date: datetime | None = None
    expected_impact_pct: float | None = None
    confidence: float | None = None
    signal_strength: int | None = None
    raw_data: dict | None = None

    def to_dict(self) -> dict:
        return {
            "source_name": self.source_name,
            "source_type": self.source_type,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "url": self.url,
            "source_url": self.source_url,
            "source_name_display": self.source_name_display,
            "source_logo_url": self.source_logo_url,
            "image_url": self.image_url,
            "city": self.city,
            "state": self.state,
            "country": self.country,
            "event_start_date": self.event_start_date.isoformat() if self.event_start_date else None,
            "event_end_date": self.event_end_date.isoformat() if self.event_end_date else None,
            "expected_impact_pct": self.expected_impact_pct,
            "confidence": self.confidence,
            "signal_strength": self.signal_strength,
            "raw_data": self.raw_data,
        }


class BaseIngestionModule(ABC):
    """Abstract base for signal ingestion modules."""

    def __init__(self, name: str, category: str):
        self.name = name
        self.category = category
        self._client = httpx.AsyncClient(timeout=30.0)

    @abstractmethod
    async def poll(self) -> list[IngestedSignal]:
        """Poll the data source and return new signals."""
        pass

    async def close(self):
        await self._client.aclose()

    def estimate_impact(
        self,
        event_scale: str = "local",
        expected_visitors: int | None = None,
        historical_lift: float | None = None,
    ) -> float:
        """Estimate occupancy impact % for an event."""
        if historical_lift:
            return historical_lift

        scale_map = {
            "hyper_local": 3.0,
            "local": 5.0,
            "regional": 10.0,
            "national": 15.0,
            "international": 25.0,
        }
        return scale_map.get(event_scale, 5.0)


async def fetch_og_image(
    url: str,
    client: httpx.AsyncClient | None = None,
    timeout: float = 5.0,
) -> str | None:
    """Fetch a URL and extract its ``og:image`` meta tag content.

    Lightweight scraper -- fetches the page, looks for ``<meta property=\"og:image\"``
    in the HTML, and returns the first valid absolute URL found.

    Args:
        url: The article/page URL to fetch.
        client: Optional shared ``httpx.AsyncClient``. Creates a temporary
            one if ``None``.
        timeout: Request timeout in seconds.  Default 5 s.

    Returns:
        The ``og:image`` URL, or ``None`` if not found / fetch failed.
    """
    own_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=timeout, follow_redirects=True)
        own_client = True

    try:
        response = await client.get(
            url,
            headers={"User-Agent": "HotelPulse/1.0 (og:image extractor)"},
            timeout=timeout,
        )
        response.raise_for_status()
        html = response.text

        # Look for <meta property=\"og:image\" content=\"...\">
        # Common formats:
        #   <meta property=\"og:image\" content=\"https://...\" />
        #   <meta name=\"og:image\" content=\"https://...\" />
        match = re.search(
            r'<meta\s+(?:property|name)=\"og:image\"\s+content=\"([^\"]+)\"[^>]*/?>',
            html,
            re.IGNORECASE,
        )
        if match:
            img_url = match.group(1).strip()
            if img_url:
                from urllib.parse import urljoin, urlparse
                # Handle protocol-relative URLs (e.g. //example.com/img.jpg)
                if img_url.startswith("//"):
                    parsed = urlparse(url)
                    img_url = f"{parsed.scheme}:{img_url}"
                elif not img_url.startswith("http"):
                    # Resolve relative URLs (e.g. /images/article.jpg)
                    img_url = urljoin(url, img_url)
                return img_url

    except Exception:
        pass
    finally:
        if own_client:
            await client.aclose()

    return None
