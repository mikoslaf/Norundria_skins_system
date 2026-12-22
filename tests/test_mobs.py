"""Skiny mobów: modele, wykrywanie, zapis dla CustomNPC, metadane, wysyłka, migracja i miniatury."""

import base64
import io
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import encode, make_image, make_skin
from fastapi.testclient import TestClient
from nbt_build import B, C, L, S, data, region_file
from PIL import Image

from norundria_skins import imaging, metadata, migrate, mobs, world
from norundria_skins.app import App
from norundria_skins.catalog import Catalog
from norundria_skins.cli import model_text
from norundria_skins.uploader import UploadError
from norundria_skins.web import thumbnails
from norundria_skins.web.server import create_app

MODELS = {model.id: model for model in mobs.models()}
DETECTED = [model.id for model in mobs.models() if model.detect]
LAYOUT = json.loads((mobs.STATIC / "skin-layout.json").read_text(encoding="utf-8"))["parts"]


def paint(size, rects, seed=0, scale=1) -> Image.Image:
    """Tekstura z zamalowanymi (losowo, bez przezroczystości) tylko podanymi prostokątami."""
    generator = random.Random(seed)
    image = Image.new("RGBA", size)
    for u1, v1, u2, v2 in rects:
        for y in range(int(v1), int(v2)):
            for x in range(int(u1), int(u2)):
                image.putpixel((x, y), (generator.randrange(256), generator.randrange(256), generator.randrange(256),
                                        255))
    return image.resize((size[0] * scale, size[1] * scale), Image.Resampling.NEAREST)


def mob_texture(model_id: str, seed=0, scale=1) -> Image.Image:
    model = MODELS[model_id]
    return paint(model.texture, [rect for box in mobs.boxes(model) if not box.overlay
                                 for rect in mobs.face_rects(box)], seed, scale)


def player_texture(legacy=False, seed=0) -> Image.Image:
    rects = [rect for part in LAYOUT if not (legacy and part["id"].startswith("left"))
             for rect in mobs.face_rects(mobs.Box(tuple(part["inner"]), (0, 0, 0), tuple(part["box"])))]
    return paint((64, 32) if legacy else (64, 64), rects, seed)


# ---------------------------------------------------------------- modele

def test_models_are_consistent():
    entities = [entity for model in mobs.models() for entity in model.entities]
    assert len(entities) == len(set(entities)) and all(mobs.ENTITY_ID.fullmatch(entity) for entity in entities)
    for model in mobs.models():
        width, height = model.texture
        assert model.name and model.entities and width in (64, 128) and height in (width, width // 2)
        for box in mobs.boxes(model):
            for u1, v1, u2, v2 in mobs.face_rects(box):
                assert 0 <= u1 <= u2 <= width and 0 <= v1 <= v2 <= height, (model.id, box)


def test_customnpc_player_models_are_players():
    assert mobs.clean_entity("minecraft:pig") == "minecraft:pig"
    assert mobs.clean_entity("betteranimalsplus:nautilus") == "betteranimalsplus:nautilus"  # model spoza programu
    assert mobs.clean_entity("customnpcs:customnpcalex") == "" and mobs.player_model("customnpcs:customnpcalex") == "slim"
    for wrong in ("pig", "Minecraft:Pig", "minecraft:pig<script>", 5, None, "a" * 70 + ":b"):
        assert mobs.clean_entity(wrong) == ""
    assert mobs.entity_name("minecraft:cave_spider") == "Pająk jaskiniowy"
    assert mobs.entity_name("betteranimalsplus:nautilus") == "betteranimalsplus:nautilus"
    assert mobs.model_for("minecraft:zoglin").id == "hoglin" and mobs.model_for("") is None


@pytest.mark.parametrize("model_id,size,fits", [
    ("pig", (64, 32), True), ("pig", (128, 64), True), ("pig", (64, 64), True), ("pig", (128, 128), True),
    ("pig", (32, 16), False), ("pig", (64, 48), False), ("horse", (64, 64), True), ("horse", (64, 32), False),
    ("hoglin", (128, 64), True), ("hoglin", (256, 256), True), ("hoglin", (64, 64), False),
])
def test_fits(model_id, size, fits):
    assert mobs.fits(MODELS[model_id], *size) is fits


def test_for_game_doubles_every_row():
    image = Image.new("RGBA", (4, 2))
    image.paste((255, 0, 0, 255), (0, 0, 4, 1))
    image.paste((0, 0, 255, 128), (0, 1, 4, 2))
    square = mobs.for_game(image)
    assert square.size == (4, 4)
    assert [square.getpixel((0, y)) for y in range(4)] == [(255, 0, 0, 255)] * 2 + [(0, 0, 255, 128)] * 2
    assert mobs.for_game(square) is square


# ---------------------------------------------------------------- wykrywanie

@pytest.mark.parametrize("model_id", DETECTED)
def test_detects_every_mob_also_hd_and_stretched(model_id):
    model = MODELS[model_id]
    texture = mob_texture(model_id)
    assert mobs.detect(texture) == model.entity
    assert mobs.detect(mob_texture(model_id, seed=1, scale=2)) == model.entity
    assert mobs.detect(mobs.for_game(texture)) == model.entity  # tak skin moba leży w repozytorium


@pytest.mark.parametrize("image", [
    player_texture(), player_texture(legacy=True), make_image(64, 64), make_image(64, 32), make_image(128, 128),
    make_image(128, 64), make_image(64, 64, slim=True), Image.new("RGBA", (64, 64)), make_image(100, 50),
], ids=["classic", "legacy", "noise", "noise-legacy", "noise-hd", "noise-hd-legacy", "slim", "empty", "odd"])
def test_player_skins_stay_players(image):
    assert mobs.detect(image) == ""


def test_player_skin_painted_only_on_the_outer_layer_is_a_player():
    inner = player_texture()
    outer = Image.new("RGBA", (64, 64))
    for part in LAYOUT:
        (u, v), (ou, ov) = part["inner"], part["outer"]
        width, height, depth = part["box"]
        box = (u, v, u + 2 * (width + depth), v + height + depth)
        outer.paste(inner.crop(box), (ou, ov))
    player, _ = mobs.scores(outer)
    assert player > 0.9 and mobs.detect(outer) == ""


def test_zombie_texture_is_a_player_skin_until_chosen():
    assert mobs.detect(mob_texture("zombie")) == ""  # ten sam układ co skin gracza


# ---------------------------------------------------------------- geometria

def test_quads_follow_minecraft_box_layout():
    box = mobs.Box((0, 0), (0, 0, 0), (8, 8, 8))
    down, up, west, north, east, south = mobs.quads(box)
    points, uvs, normal = north  # przód: wierzchołki v0, v7, v2, v1 z gry
    assert points == [(8, 0, 0), (0, 0, 0), (0, 8, 0), (8, 8, 0)] and normal == (0, 0, -1)
    assert uvs == [(16, 8), (8, 8), (8, 16), (16, 16)]
    assert up[1] == [(24, 8), (16, 8), (16, 0), (24, 0)]  # spód ma odwrócone v
    mirrored = mobs.quads(mobs.Box((0, 0), (0, 0, 0), (8, 8, 8), mirror=True))
    points, uvs, normal = mirrored[3]
    assert points == [(0, 8, 0), (8, 8, 0), (8, 0, 0), (0, 0, 0)] and uvs == [(16, 16), (8, 16), (8, 8), (16, 8)]
    assert mirrored[2][2] == (1, 0, 0)  # ściana „zachodnia” po odbiciu leży po stronie +x


def test_mob_stands_on_the_ground_and_looks_forward():
    quads = mobs.world_quads(MODELS["pig"])
    assert len(quads) == 7 * 6
    ys = [y for quad in quads for _, y, _ in quad.points]
    assert min(ys) == pytest.approx(0) and max(ys) == pytest.approx(16)
    snout = [quad for quad in quads if quad.uvs[1] == (17, 17)]  # przód ryjka: uv (16 + 1, 16 + 1)
    assert snout and min(z for _, _, z in snout[0].points) > 10  # głowa jest z przodu, w stronę +z


@pytest.mark.skipif(shutil.which("node") is None, reason="brak Node.js (potrzebny tylko do testów)")
def test_page_and_thumbnails_build_the_same_models():
    """Podgląd 3D na stronie (mob-models.js) i miniatury (mobs.py) czytają mob-models.json tak samo."""
    script = ("import { readFileSync } from 'node:fs'; import { index, modelBounds } from './mob-models.js';"
              "const data = JSON.parse(readFileSync('../mob-models.json', 'utf8'));"
              "console.log(JSON.stringify(index(data).models.map((model) => [model.id, modelBounds(model)])));")
    result = subprocess.run([shutil.which("node"), "--input-type=module", "-e", script], capture_output=True,
                            text=True, encoding="utf-8", timeout=60, cwd=mobs.STATIC / "js")
    assert result.returncode == 0, result.stderr
    page = dict(json.loads(result.stdout))
    assert page.keys() == MODELS.keys()
    for model_id, model in MODELS.items():
        points = [point for quad in mobs.world_quads(model) for point in quad.points]
        lowest = [min(point[axis] for point in points) for axis in range(3)]
        highest = [max(point[axis] for point in points) for axis in range(3)]
        bounds = page[model_id]
        assert bounds["min"] == pytest.approx(lowest) and bounds["max"] == pytest.approx(highest), model_id


def test_hidden_parts_are_left_out_of_the_view():
    assert len(mobs.world_quads(MODELS["slime"])) == 4 * 6  # zewnętrzną galaretę rysuje gra
    assert all(not quad.translucent for quad in mobs.world_quads(MODELS["slime"]))
    assert any(quad.translucent for quad in mobs.world_quads(MODELS["npcslime"]))


# ---------------------------------------------------------------- metadane i wysyłka

def test_metadata_keeps_only_a_valid_entity():
    image = make_image()
    assert metadata.read_metadata(metadata.encode_png(image, {"entity": "minecraft:cow"}))["entity"] == "minecraft:cow"
    for wrong in ("<b>", "customnpcs:customnpc", 7, ""):
        assert metadata.read_metadata(metadata.encode_png(image, {"entity": wrong}))["entity"] == ""
    assert "entity" not in metadata.read_metadata(metadata.encode_png(image, {}))  # skin sprzed skinów mobów


def test_mob_texture_is_stretched_for_the_game(uploader):
    texture = mob_texture("pig")
    prepared = uploader.prepare(encode(texture), name="Świnka")
    assert prepared.entity == "minecraft:pig" and prepared.detected and prepared.model == "unknown"
    assert (prepared.width, prepared.height) == (64, 64)
    assert any("każdy wiersz dwa razy" in warning for warning in prepared.warnings)
    stored, _ = imaging.decode(prepared.png)
    assert stored.tobytes() == mobs.for_game(texture).tobytes()
    assert metadata.read_metadata(prepared.png)["entity"] == "minecraft:pig"
    again = uploader.prepare(prepared.png)  # plik pobrany z galerii i dodany ponownie: ten sam skin
    assert again.entity == "minecraft:pig" and again.digest == prepared.digest


def test_chosen_model_wins_over_detection(uploader):
    texture = encode(mob_texture("pig"))
    player = uploader.prepare(texture, entity="")
    assert player.entity == "" and (player.width, player.height) == (64, 32) and player.model == "classic"
    assert json.loads(Image.open(io.BytesIO(player.png)).text["norundria"])["entity"] == ""  # wybór zapisany
    again = uploader.prepare(player.png)  # dodany ponownie z galerii: dalej skin gracza, bez zgadywania
    assert again.entity == "" and not again.detected and again.digest == player.digest
    cow = uploader.prepare(make_skin(1), entity="minecraft:cow")
    assert cow.entity == "minecraft:cow" and not cow.detected and (cow.width, cow.height) == (64, 64)
    alex = uploader.prepare(make_skin(1), entity="customnpcs:customnpcalex")
    assert alex.entity == "" and alex.model == "slim"
    with pytest.raises(UploadError, match="Nieznany model"):
        uploader.prepare(make_skin(1), entity="świnia")


def test_upload_result_and_console_line(uploader):
    result = uploader.add(lambda: encode(mob_texture("spider")), name="Pajęczyca")
    assert result.entity == "minecraft:spider" and result.skin.meta["entity"] == "minecraft:spider"
    assert model_text(result) == "model moba Pająk (minecraft:spider), rozpoznany sam"
    assert model_text(uploader.add(lambda: make_skin(2))) == "model klasyczny"


def old_skin(store, image: Image.Image, name: str) -> str:
    """Skin dodany do repo, zanim program znał moby: metadane bez pola entity. Zwraca ścieżkę."""
    path = f"skins/npc/{name}--{imaging.pixel_hash(image)[:12]}.png"
    store.files[path] = metadata.encode_png(image, {"name": name, "model": "unknown"})
    return path


def test_old_skins_get_their_model_guessed_once(uploader, store, settings, monkeypatch):
    old_skin(store, mob_texture("horse"), "kon")
    old_skin(store, player_texture(), "gracz")
    store.files["skins/npc/bez-metadanych--0123456789ab.png"] = encode(mob_texture("wolf", seed=3))
    catalog = uploader.catalog
    catalog.refresh()
    catalog.load_details(catalog.skins())
    found = {skin.slug: skin for skin in catalog.skins()}
    assert (found["kon"].entity, found["kon"].guessed) == ("minecraft:horse", True)
    assert (found["gracz"].entity, found["gracz"].guessed) == ("", False)
    assert found["bez-metadanych"].entity == "minecraft:wolf" and found["bez-metadanych"].guessed
    added = uploader.add(lambda: encode(mob_texture("horse", seed=1)), name="Nowy koń")
    assert added.skin.entity == "minecraft:horse" and not added.skin.guessed  # nowy skin mówi to sam
    saved = json.loads((catalog.cache_dir / "moby.json").read_text(encoding="utf-8"))
    assert saved["version"] == mobs.detection_version() and sorted(saved["guesses"].values()) == [
        "", "minecraft:horse", "minecraft:wolf"]

    monkeypatch.setattr(mobs, "detect", lambda image: pytest.fail("wynik powinien być zapamiętany"))
    store._seen = None  # następne uruchomienie programu: nowa lista z GitHuba
    fresh = Catalog(store, settings.data_dir)
    fresh.refresh()
    fresh.load_details(fresh.skins())
    assert {skin.slug: skin.entity for skin in fresh.skins()}["kon"] == "minecraft:horse"


def test_guesses_are_counted_again_after_detection_changes(uploader, store, monkeypatch):
    old_skin(store, mob_texture("pig"), "swinia")
    uploader.catalog.refresh()
    uploader.catalog.load_details(uploader.catalog.skins())
    cache = uploader.catalog.cache_dir / "moby.json"
    saved = json.loads(cache.read_text(encoding="utf-8"))
    cache.write_text(json.dumps({**saved, "version": "stara"}), encoding="utf-8")
    calls = []
    monkeypatch.setattr(mobs, "detect", lambda image: calls.append(1) or "minecraft:cow")
    store._seen = None
    fresh = Catalog(store, uploader.catalog.cache_dir.parent)
    fresh.refresh()
    fresh.load_details(fresh.skins())
    assert calls == [1] and fresh.skins()[0].entity == "minecraft:cow"
    cache.write_text("{zepsuty", encoding="utf-8")
    assert Catalog(store, uploader.catalog.cache_dir.parent)._read_guesses() == {}


# ---------------------------------------------------------------- migracja

def clone(url: str, entity: str | None = None) -> bytes:
    model = f'    "NpcModelData": {{\r\n        "EntityName": "{entity}"\r\n    }},\r\n' if entity else ""
    return f'{{\r\n    "Name": "NPC",\r\n    "SkinUrl": "{url}",\r\n{model}    "Size": 5\r\n}}\r\n'.encode()


def test_entity_of_a_clone_file():
    assert migrate._file_entity(clone("x", "minecraft:pig")) == "minecraft:pig"
    assert migrate._file_entity(clone("x")) == ""
    assert migrate._file_entity(clone("x", "minecraft:pig") + clone("y", "minecraft:cow")) is None


def place(entity):
    return migrate.Place(Path("a.json"), "a.json", "NPC", entity)


def test_entity_of_a_skin_from_its_npcs():
    pig, player_skin = mob_texture("pig"), player_texture()
    assert migrate.npc_entity([place("minecraft:pig"), place("minecraft:pig")], pig) == "minecraft:pig"
    assert migrate.npc_entity([place("minecraft:pig"), place("")], pig) == ""  # NPC-gracz: bez rozciągania
    assert migrate.npc_entity([place("customnpcs:customnpcalex")], player_skin) == "customnpcs:customnpcalex"
    assert migrate.npc_entity([place(None)], pig) is None
    assert migrate.npc_entity([place("minecraft:silverfish")], player_skin) == ""  # skin gracza na rybiku
    assert migrate.npc_entity([place("minecraft:zombie")], player_skin) == "minecraft:zombie"
    assert migrate.npc_entity([place("betteranimalsplus:nautilus")], player_skin) == "betteranimalsplus:nautilus"


def test_migration_keeps_the_npc_model(uploader, tmp_path, monkeypatch):
    links = {"https://i.imgur.com/swinia.png": encode(mob_texture("pig")),
             "https://i.imgur.com/krowa.png": encode(mob_texture("cow"))}
    monkeypatch.setattr(imaging, "fetch_url", lambda url, **_: links[url])
    folder = tmp_path / "clones" / "1"
    folder.mkdir(parents=True)
    (folder / "Świnia.json").write_bytes(clone("https://i.imgur.com/swinia.png", "minecraft:pig"))
    (folder / "Krowa gracz.json").write_bytes(clone("https://i.imgur.com/krowa.png"))  # model gracza
    plan = migrate.analyze(uploader, tmp_path / "clones")
    pig, cow = plan.ready["https://i.imgur.com/swinia.png"], plan.ready["https://i.imgur.com/krowa.png"]
    assert pig.entity == "minecraft:pig" and not pig.detected and (pig.width, pig.height) == (64, 64)
    assert cow.entity == "" and (cow.width, cow.height) == (64, 32)


def test_world_npc_model(tmp_path):
    npc = C(id=S("customnpcs:customnpc"), Name=S("Prosiak"), SkinUrl=S("https://i.imgur.com/p.png"), UsingSkinUrl=B(2),
            NpcModelData=C(EntityName=S("minecraft:pig")))
    plain = C(id=S("customnpcs:customnpc"), Name=S("Kowal"), SkinUrl=S("https://i.imgur.com/k.png"))
    chunk = data(C(Level=C(Entities=L(npc, plain))))
    region, _ = region_file({0: chunk})
    (tmp_path / "region").mkdir()
    (tmp_path / "region" / "r.0.0.mca").write_bytes(region)
    _, found, problems = world.scan(tmp_path)
    assert not problems and {item.name: item.entity for item in found} == {"Prosiak": "minecraft:pig", "Kowal": ""}


# ---------------------------------------------------------------- miniatury i strona

def test_mob_thumbnail():
    png = thumbnails.mob_view(encode(mobs.for_game(mob_texture("wolf"))), "minecraft:wolf")
    image = Image.open(io.BytesIO(png))
    assert image.size == thumbnails.MOB_SIZE
    alpha = image.getchannel("A")
    assert alpha.getextrema() == (0, 255) and alpha.getpixel((0, 0)) == 0  # mob na przezroczystym tle
    texture = make_image()
    flat = Image.open(io.BytesIO(thumbnails.mob_view(encode(texture), "betteranimalsplus:nautilus")))
    assert flat.size == (192, 192)  # model, którego program nie zna: sama tekstura, piksel na 3×3
    assert flat.convert("RGBA").resize((64, 64), Image.Resampling.NEAREST).tobytes() == texture.tobytes()
    big = Image.open(io.BytesIO(thumbnails.mob_view(encode(make_image(512, 256)), "betteranimalsplus:nautilus")))
    assert big.size == (300, 150)


CLIENT = {"X-Requested-With": "norundria"}


@pytest.fixture
def client(settings, store, uploader):
    app = App(settings, store, uploader.catalog, uploader)
    return TestClient(create_app(app), base_url=f"http://localhost:{settings.web_port}",
                      raise_server_exceptions=False)


def test_gallery_api_for_mob_skins(client, store):
    old = old_skin(store, mob_texture("spider"), "pajak")  # z repo sprzed skinów mobów
    pig = encode(mob_texture("pig"))
    preview = client.post("/api/preview/file", files={"file": ("swinia.png", pig, "image/png")}, headers=CLIENT)
    assert preview.status_code == 200 and preview.json()["entity"] == "minecraft:pig"
    added = client.post("/api/import/file", files={"file": ("swinia.png", pig, "image/png")}, headers=CLIENT).json()
    assert added["entity"] == "minecraft:pig" and added["detected"] is True
    player = client.post("/api/import/file", files={"file": ("gracz.png", pig, "image/png")},
                         data={"entity": "player"}, headers=CLIENT).json()  # pusty napis formularz gubi
    assert player["entity"] == "" and player["id"] != added["id"]
    listed = {skin["id"]: skin for skin in client.get("/api/skins", headers=CLIENT).json()["skins"]}
    assert listed[added["id"]]["entity"] == "minecraft:pig" and listed[player["id"]]["entity"] == ""
    assert (listed[added["id"]]["width"], listed[added["id"]]["height"]) == (64, 64)
    thumb = client.get(f"/api/skins/{added['id']}/thumb.png", headers=CLIENT)
    assert Image.open(io.BytesIO(thumb.content)).size == thumbnails.MOB_SIZE
    assert listed[added["id"]]["guessed"] is False
    spider = next(skin for skin in listed.values() if skin["name"] == "pajak")
    assert spider["entity"] == "minecraft:spider" and spider["guessed"] is True and old.endswith(spider["id"] + ".png")
    thumb = client.get(f"/api/skins/{spider['id']}/thumb.png", headers=CLIENT)
    assert Image.open(io.BytesIO(thumb.content)).size == thumbnails.MOB_SIZE
    chosen = client.post("/api/import/pixels", headers=CLIENT, json={
        "width": 64, "height": 64, "name": "Krówka", "entity": "minecraft:cow",
        "data": base64.b64encode(make_image(seed=5).tobytes()).decode()}).json()
    assert chosen["entity"] == "minecraft:cow" and chosen["detected"] is False
