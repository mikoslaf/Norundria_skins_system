// Zestawy pancerzy: miejsca na postaci, liczby do gry, cena i waga (armour-set.js, armour.json).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  Armoury, FORTRESS, NAME_LIMIT, SLOTS, ZONES, coins, copyName, exact, fingerprint, kilos, labelCounts, labelsOf, matches, put, sidesOf,
  strengthened, takeOff, whole,
} from "../../norundria_skins/web/static/js/armour-set.js";

const data = JSON.parse(readFileSync(new URL("../../norundria_skins/web/static/armour.json", import.meta.url), "utf8"));
const armoury = new Armoury(data);
const wear = (pieces) => Object.fromEntries(Object.entries(pieces).map(([slot, [item, quality = "dobra"]]) => [slot, { item, quality }]));
const line = (worn) => armoury.totals(worn).map(whole).join(" ");
const plain = (text) => text.replaceAll("\u00a0", " "); // liczba i jednostka są sklejone twardą spacją
const sums = (worn) => plain(`${coins(armoury.sums(worn).price)}, ${kilos(armoury.sums(worn).weight)}`);

test("tabela przedmiotów jest pełna i każdy ma swoje miejsce", () => {
  assert.deepEqual(data.qualities.map(({ name }) => name), ["Beznadziejna", "Słaba", "Standardowa", "Dobra", "Wyśmienita", "Unikat"]);
  assert.equal(data.items.length, 35);
  for (const field of ["id", "name"]) assert.equal(new Set(data.items.map((item) => item[field])).size, 35);
  const kinds = new Set(SLOTS.map(({ kind }) => kind));
  for (const item of data.items) {
    assert.match(item.id, /^[a-z0-9-]{1,40}$/, item.id); // tylko takie przyjmuje serwer
    assert.ok(kinds.has(item.fits), item.id);
    assert.ok(item.covers.length && item.covers.every((zone) => ["head", "torso", "arms", "legs"].includes(zone)), item.id);
    assert.deepEqual([item.points.length, item.price.length, item.weight.length], [6, 6, 6], item.id);
    for (let i = 0; i < 6; i++) { // lepsza jakość niczego nie osłabia, jest droższa i nie waży więcej
      assert.equal(item.points[i].length, 3, item.id);
      assert.ok(item.points[i].every((value, type) => value > (item.points[i - 1]?.[type] ?? 0)), item.id);
      assert.ok(item.price[i] > (item.price[i - 1] ?? 0) && item.weight[i] > 0 && item.weight[i] <= (item.weight[i - 1] ?? Infinity), item.id);
    }
  }
  for (const { id, zone } of SLOTS) {
    assert.ok(armoury.choices(id).length >= 2, id);
    assert.ok(armoury.choices(id).every((item) => item.covers.includes(zone)), id);
  }
});

// Te identyfikatory trafiają do zapisanych zestawów, więc się nie zmieniają, nawet gdy przedmiot dostaje inną nazwę.
// Znikają tylko razem z przedmiotem wycofanym z systemu: zestaw pokazuje go wtedy jako część, której program nie liczy.
const USED_IDS = `
  armet barbuta basinet bigwant-brygantynowy bigwanty bigwanty-skorzane brygantyna czepiec-pikowany helm-garnczkowy
  helm-skorzany helm-stozkowy helm-zabi-pysk kapalin kaptur-kolczy kirys kirys-skorzany klappenvisier kolcza-kamizelka
  kolcza-koszula kolcza-tunika lebka nareczak-brygantynowy nareczaki nareczaki-skorzane nogawice-kolcze
  nogawice-pikowane przeszywana-kamizelka przeszywana-tunika przeszywanica rekawica-brygantynowa rekawice-pancerne
  rekawice-skorzane salada trzewiki-pancerne trzewiki-skorzane
`.trim().split(/\s+/);

test("identyfikatory z zapisanych zestawów się nie zmieniły", () => {
  assert.deepEqual(USED_IDS.filter((id) => !armoury.items.has(id)), []);
  assert.equal(USED_IDS.length, 35);
  const limbs = ["right", "left"].flatMap((side) => ["hand", "arm2", "leg3", "foot"].map((kind) => `${side}-${kind}`));
  assert.deepEqual(SLOTS.map(({ id }) => id).sort(), ["head2", "head1", "torso3", "torso2", "torso1", "trousers", ...limbs].sort());
  assert.deepEqual(data.qualities.map(({ id }) => id), ["beznadziejna", "slaba", "standardowa", "dobra", "wysmienita", "unikatowa"]);
});

test("wartości zgadzają się z cennikiem", () => {
  const row = (name, quality) => {
    const { points, price, weight } = armoury.values({ item: data.items.find((item) => item.name === name).id, quality });
    return plain(`${exact(points)} ${coins(price)} ${kilos(weight)}`);
  };
  assert.equal(row("Armet", "beznadziejna"), "7,5/7,5/4,5 32,5 ₳ 4 kg");
  assert.equal(row("Klappenvisier", "wysmienita"), "37,5/32,5/22,5 2275 ₳ 3,37 kg");
  assert.equal(row("Hełm żabi pysk", "unikatowa"), "54/51/42 5600 ₳ 7,5 kg");
  assert.equal(row("Kolczuga", "standardowa"), "15/10,5/1,5 300 ₳ 8 kg");
  assert.equal(row("Naręczak brygantynowy", "slaba"), "12/8/8 33,75 ₳ 3 kg");
  assert.equal(row("Rękawica brygantynowa", "dobra"), "12/8/8 135 ₳ 1,125 kg");
  assert.equal(row("Nogawice pikowane", "standardowa"), "9/6/9 18 ₳ 2 kg");
});

test("na postaci są miejsca ze zrzutu ekranu z gry i spodnie z cennika", () => {
  assert.deepEqual(SLOTS.map(({ name }) => name), [
    "G. głowa",
    "D. głowa",
    "P. dłoń", "P. ręka", "G. tors", "L. ręka", "L. dłoń",
    "Ś. tors",
    "P. noga", "D. tors", "L. noga",
    "P. stopa", "Spodnie", "L. stopa",
  ]);
  const names = (id) => armoury.choices(id).map(({ name }) => name);
  assert.deepEqual(names("head1"), ["Kaptur kolczy", "Czepiec pikowany"]);
  assert.deepEqual(names("torso2"), ["Kolcza kamizelka", "Kolczuga", "Kolcza tunika"]);
  assert.deepEqual(names("trousers"), ["Nogawice kolcze", "Nogawice pikowane"]);
  assert.deepEqual(names("left-hand"), names("right-hand"));
});

test("liczby są w kolejności z gry i rosną ze wszystkim, co chroni daną strefę", () => {
  assert.deepEqual(ZONES.map(([, name]) => name), ["Głowa", "Tułów", "Lewa ręka", "Prawa ręka", "Lewa noga", "Prawa noga"]);
  assert.equal(line({}), "0/0/0 0/0/0 0/0/0 0/0/0 0/0/0 0/0/0");
  assert.equal(line(wear({ head2: ["armet"] })), "30/30/18 0/0/0 0/0/0 0/0/0 0/0/0 0/0/0");
  assert.equal(line(wear({ torso2: ["kolcza-kamizelka"] })), "0/0/0 20/14/2 0/0/0 0/0/0 0/0/0 0/0/0");
  assert.equal(line(wear({ torso2: ["kolcza-koszula"] })), "0/0/0 20/14/2 20/14/2 20/14/2 0/0/0 0/0/0");
  assert.equal(line(wear({ torso2: ["kolcza-tunika"] })), "0/0/0 20/14/2 20/14/2 20/14/2 20/14/2 20/14/2");
  assert.equal(line(wear({ trousers: ["nogawice-pikowane"] })), "0/0/0 0/0/0 0/0/0 0/0/0 12/8/12 12/8/12"); // jedna rzecz na obie nogi
  // Prawa ręka jest w grze czwarta, a lewa noga piąta.
  assert.equal(line(wear({ "right-hand": ["rekawice-pancerne"] })), "0/0/0 0/0/0 0/0/0 14/10/6 0/0/0 0/0/0");
  assert.equal(line(wear({ "left-foot": ["trzewiki-pancerne"] })), "0/0/0 0/0/0 0/0/0 0/0/0 14/10/6 0/0/0");
});

test("ułamki sumują się dokładnie, a w dół zaokrągla się dopiero suma", () => {
  const arm = armoury.totals(wear({ "left-hand": ["rekawice-pancerne", "standardowa"], torso2: ["kolcza-koszula", "standardowa"] }))[2];
  assert.equal(exact(arm), "25,5/18/6"); // 10,5+15 / 7,5+10,5 / 4,5+1,5
  assert.equal(whole(arm), "25/18/6");
  assert.equal(whole([999, 1000, 29999]), "0/1/29");
});

test("pełny zestaw: strefy, cena i waga zgadzają się z rachunkiem z cennika", () => {
  const worn = wear({
    head2: ["helm-zabi-pysk"], head1: ["kaptur-kolczy"], torso3: ["brygantyna"], torso2: ["kolcza-koszula"], torso1: ["przeszywana-tunika"],
    "right-arm2": ["nareczaki"], "left-arm2": ["nareczaki-skorzane"], "right-hand": ["rekawice-pancerne"], "left-hand": ["rekawice-skorzane"],
    trousers: ["nogawice-kolcze"], "right-leg3": ["bigwanty"], "left-leg3": ["bigwant-brygantynowy"],
    "right-foot": ["trzewiki-pancerne"], "left-foot": ["trzewiki-skorzane"],
  });
  assert.equal(Object.keys(worn).length, SLOTS.length);
  assert.equal(line(worn), [
    "56/48/30", // 36+20 / 34+14 / 28+2
    "56/38/30", // 24+20+12 / 16+14+8 / 16+2+12
    "50/34/32", // kolczuga 20/14/2, tunika 12/8/12, naręczak skórzany 12/8/12, rękawica skórzana 6/4/6
    "74/52/32", // kolczuga 20/14/2, tunika 12/8/12, naręczak 28/20/12, rękawica 14/10/6
    "62/42/36", // tunika 12/8/12, nogawice 20/14/2, bigwant brygantynowy 24/16/16, trzewik skórzany 6/4/6
    "74/52/32", // tunika 12/8/12, nogawice 20/14/2, bigwant 28/20/12, trzewik 14/10/6
  ].join(" "));
  // 1440+450+1080+900+243 + 324+81+180+45 + 450+324+243+180+45 i 7,5+3+4,5+6+4,5 + 3+0,75+1,5+0,375 + 3+3+2,25+1,125+0,375
  assert.equal(sums(worn), "5985 ₳, 40,875 kg");
});

test("cena i waga: rzeczy na ręce i nogi są na sztuki, a spodnie i ubrania liczą się raz", () => {
  assert.equal(sums({}), "0 ₳, 0 kg");
  const arm = wear({ "right-arm2": ["nareczak-brygantynowy", "slaba"] });
  assert.equal(sums(arm), "33,75 ₳, 3 kg");
  assert.equal(sums(put(arm, "right-arm2", arm["right-arm2"], true)), "67,5 ₳, 6 kg");
  assert.equal(sums(wear({ trousers: ["nogawice-kolcze", "beznadziejna"], torso1: ["przeszywana-tunika", "beznadziejna"] })), "19,25 ₳, 10 kg");
  assert.deepEqual([coins(28_735_000), kilos(7_500)], ["28\u00a0735\u00a0₳", "7,5\u00a0kg"]); // odstęp dopiero od pięciu cyfr
});

test("obie strony naraz: to samo trafia na obie ręce albo nogi i z obu schodzi", () => {
  const worn = wear({ "left-arm2": ["nareczaki", "slaba"], head2: ["armet"] });
  const piece = { item: "nareczaki-skorzane", quality: "dobra" };
  const arms = put(worn, "right-arm2", piece, true); // inna rzecz po drugiej stronie ustępuje
  assert.deepEqual(arms, { head2: worn.head2, "right-arm2": piece, "left-arm2": piece });
  assert.deepEqual(put(worn, "right-arm2", piece), { ...worn, "right-arm2": piece }); // bez tej opcji tylko jedna strona
  assert.deepEqual(takeOff(arms, "left-arm2"), { head2: worn.head2, "right-arm2": piece });
  assert.deepEqual(takeOff(arms, "left-arm2", true), { head2: worn.head2 });
  assert.deepEqual(takeOff(wear({ "right-hand": ["rekawice-pancerne"], "left-hand": ["rekawice-skorzane"] }), "right-hand", true), {});
  assert.deepEqual(worn, wear({ "left-arm2": ["nareczaki", "slaba"], head2: ["armet"] })); // zmiany nie ruszają poprzedniego stanu

  assert.deepEqual(put({}, "head2", piece, true), { head2: piece }); // głowa i spodnie nie mają drugiej strony
  assert.deepEqual([sidesOf("left-foot", true), sidesOf("left-foot", false), sidesOf("torso1", true), sidesOf("trousers", true)],
    [["left-foot", "right-foot"], ["left-foot"], ["torso1"], ["trousers"]]);
});

test("jakość całego zestawu: każda część o stopień, najdalej do skrajnej", () => {
  const worn = wear({ head2: ["armet", "wysmienita"], head1: ["kaptur-kolczy", "unikatowa"], torso1: ["przeszywanica", "beznadziejna"] });
  const grades = (slots) => Object.values(slots).map(({ quality }) => quality);
  assert.deepEqual(grades(armoury.regrade(worn, 1)), ["unikatowa", "unikatowa", "slaba"]);
  assert.deepEqual(grades(armoury.regrade(worn, -1)), ["dobra", "wysmienita", "beznadziejna"]);
  assert.equal(line(armoury.regrade(wear({ head2: ["armet", "standardowa"] }), 1)), line(wear({ head2: ["armet", "dobra"] })));
  assert.deepEqual(armoury.regrade(armoury.regrade(wear({ head2: ["armet"] }), 1), -1), wear({ head2: ["armet"] }));
  assert.deepEqual(armoury.regrade({}, 1), {});
  // Rzecz z nowszej wersji programu zmienia się razem z resztą, a nieznanej jakości nie ma o ile zmienić.
  assert.deepEqual(armoury.regrade({ head1: { item: "helm-z-przyszlosci", quality: "dobra" }, tail: { item: "armet", quality: "boska" } }, 1),
    { head1: { item: "helm-z-przyszlosci", quality: "wysmienita" }, tail: { item: "armet", quality: "boska" } });
});

test("zestaw z pliku bez zmian, a nieznane części osobno, więc nie giną przy zapisie", () => {
  const worn = wear({ head2: ["armet"], "left-arm2": ["nareczaki-skorzane", "slaba"] });
  assert.deepEqual(armoury.read(JSON.parse(JSON.stringify(worn))), { worn, unknown: {} });
  const unknown = {
    tail: { item: "armet", quality: "dobra" }, head1: { item: "helm-z-przyszlosci", quality: "dobra" },
    torso3: { item: "kirys", quality: "boska" }, torso1: { item: "armet", quality: "dobra" },
  };
  assert.deepEqual(armoury.read({ ...unknown, ...worn }), { worn, unknown });
});

test("zestaw sprzed cennika: zostają rzeczy, które mają swoje miejsce, a wycofane program wypisze osobno", () => {
  const { worn, unknown } = armoury.read(wear({
    head2: ["armet"], head1: ["czepiec-pikowany"], blank: ["blank"], neck2: ["kaptur-kolczy"], torso1: ["przeszywana-tunika"],
    "right-arm2": ["nareczaki"], "left-arm2": ["zarekawy"], "right-leg3": ["bigwanty"], "right-leg1": ["spodnie-pikowane"], "right-leg2": ["nogawice-kolcze"],
  }));
  assert.deepEqual(Object.keys(worn), ["head2", "head1", "torso1", "right-arm2", "right-leg3"]);
  assert.deepEqual(Object.keys(unknown), ["blank", "neck2", "left-arm2", "right-leg1", "right-leg2"]);
  assert.equal(sums(worn), "2205 ₳, 15 kg"); // 1170+144+243+324+324 i 3+1,5+4,5+3+3
});

test("zmiana wartości w tabeli zmienia liczby i cenę starego zestawu", () => {
  const worn = wear({ head2: ["armet"] });
  const items = data.items.map((item) => (item.id === "armet" ? { ...item, points: item.points.map(() => [1, 2, 3]), price: item.price.map(() => 2.01) } : item));
  const changed = new Armoury({ ...data, items });
  const read = changed.read(worn).worn;
  assert.deepEqual([whole(changed.totals(read)[0]), plain(coins(changed.sums(read).price))], ["1/2/3", "2,01 ₳"]);
});

test("Chodząca twierdza: każdy poziom dodaje 15% do dokładnej sumy, a w dół zaokrągla się dopiero wynik", () => {
  const [head] = armoury.totals(wear({ head2: ["armet", "standardowa"], head1: ["czepiec-pikowany", "standardowa"] }));
  assert.equal(exact(head), "31,5/28,5/22,5");
  assert.deepEqual(FORTRESS.map((percent) => whole(strengthened(head, percent))), ["31/28/22", "36/32/25", "40/37/29", "45/41/32", "50/45/36"]);
  assert.equal(whole(strengthened([100_000, 60_000, 20_000], 15)), "115/69/23"); // a nie 114, jak wyszłoby z 100 × 1.15
});

test("szablony: kompletne zestawy w jakości standardowej, od najlżejszego i najtańszego", () => {
  assert.equal(new Set(armoury.templates.map(({ id }) => id)).size, data.templates.length);
  let last = { price: 0, weight: 0 };
  for (const [i, { name, mine, slots }] of armoury.templates.entries()) {
    const { worn, unknown } = armoury.read(slots);
    assert.deepEqual([mine, unknown], [false, {}], name); // nie jest niczyj, więc nie da się go zapisać ani usunąć, tylko sklonować
    assert.deepEqual([...new Set(Object.values(worn).map(({ item }) => item))].sort(), [...data.templates[i].items].sort(), name); // każda rzecz ma miejsce i żadna nie zajmuje cudzego
    assert.ok(Object.values(worn).every(({ quality }) => quality === "standardowa"), name);
    assert.ok(armoury.totals(worn).flat().every((points) => points > 0), name); // nie ma niechronionej części ciała
    const { price, weight } = armoury.sums(worn);
    assert.ok(price > last.price && weight > last.weight, name);
    last = { price, weight };
  }
});

test("szablon po obu stronach ma to samo i liczy się jak zwykły zestaw", () => {
  const worn = (name) => armoury.templates.find((template) => template.name === name).slots;
  assert.deepEqual(worn("Bandyta"), {
    head1: { item: "czepiec-pikowany", quality: "standardowa" }, torso3: { item: "kirys-skorzany", quality: "standardowa" },
    torso1: { item: "przeszywanica", quality: "standardowa" }, trousers: { item: "nogawice-pikowane", quality: "standardowa" },
    "right-hand": { item: "rekawice-skorzane", quality: "standardowa" }, "left-hand": { item: "rekawice-skorzane", quality: "standardowa" },
    "right-foot": { item: "trzewiki-skorzane", quality: "standardowa" }, "left-foot": { item: "trzewiki-skorzane", quality: "standardowa" },
  });
  assert.equal(line(worn("Bandyta")), "9/6/9 18/12/18 13/9/13 13/9/13 13/9/13 13/9/13");
  assert.equal(sums(worn("Bandyta")), "300 ₳, 12 kg"); // 48+120+54+30+18+30 i 2+2+4+1+2+1
  assert.equal(line(worn("Rycerz")), "31/28/22 45/31/19 55/39/24 55/39/24 40/28/22 40/28/22");
  assert.equal(sums(worn("Rycerz")), "1962 ₳, 51 kg"); // 390+48+480+300+54+216+120+18+216+120 i 4+2+8+8+4+8+4+2+8+3
});

test("odcisk zestawu nie zależy od kolejności zakładania", () => {
  const one = wear({ head2: ["armet"], head1: ["kaptur-kolczy"] });
  const other = wear({ head1: ["kaptur-kolczy"], head2: ["armet"] });
  assert.equal(fingerprint("Straż ", one), fingerprint("Straż", other));
  assert.notEqual(fingerprint("Straż", one), fingerprint("Straż", takeOff(one, "head1")));
  assert.notEqual(fingerprint("Straż", one), fingerprint("Straże", one));
  assert.notEqual(fingerprint("Straż", one), fingerprint("Straż", one, ["Miasto"]));
  assert.equal(fingerprint("Straż", one), fingerprint("Straż", one, []));
});

test("etykiety po przecinku: bez pustych, powtórzonych i za długich", () => {
  assert.deepEqual(labelsOf(""), []);
  assert.deepEqual(labelsOf(" Straż,, straz ,Port   rzeczny, "), ["Straż", "Port rzeczny"]);
  assert.deepEqual(labelsOf("x".repeat(99)), ["x".repeat(30)]);
  assert.deepEqual(labelsOf(`${"x".repeat(29)}😀😀`), [`${"x".repeat(29)}😀`]); // znaku się nie przecina
  assert.equal(labelsOf(Array.from({ length: 20 }, (_, i) => `nr ${i}`).join()).length, 8);
});

test("szukanie: każde słowo w nazwie, nicku albo etykietach, bez różnicy przez wielkość liter i polskie znaki", () => {
  const list = [
    { name: "Straż bramy", author: "Łucja", labels: ["Miasto", "Straż"] }, { name: "Łucznik", author: "Druga osoba", labels: ["straż"] },
    { name: "Bandyta", author: "Druga osoba", labels: [] },
  ];
  const found = (text, label = "") => list.filter((build) => matches(build, { text, label })).map(({ name }) => name);
  assert.deepEqual(found("  "), ["Straż bramy", "Łucznik", "Bandyta"]);
  assert.deepEqual(found("STRAZ"), ["Straż bramy", "Łucznik"]);
  assert.deepEqual(found("łuc"), ["Straż bramy", "Łucznik"]);
  assert.deepEqual(found("bramy, lucja"), ["Straż bramy"]); // słowa z różnych miejsc i w dowolnej kolejności
  assert.deepEqual(found("bandyta straż"), []);
  assert.deepEqual(labelCounts(list), [{ key: "miasto", label: "Miasto", count: 1 }, { key: "straz", label: "Straż", count: 2 }]);
  assert.deepEqual(found("", "straz"), ["Straż bramy", "Łucznik"]);
  assert.deepEqual(found("druga", "straz"), ["Łucznik"]);
  assert.deepEqual(found("", "str"), []); // etykieta musi być cała
});

test("kopia dostaje własną nazwę, która mieści się w limicie", () => {
  assert.equal(copyName("Straż", []), "Straż (kopia)");
  assert.equal(copyName("Straż", ["Straż (kopia)"]), "Straż (kopia 2)");
  assert.equal(copyName("Straż (kopia)", ["Straż (kopia)", "Straż (kopia 2)"]), "Straż (kopia 3)");
  const long = copyName("x".repeat(NAME_LIMIT), []);
  assert.equal(long.length, NAME_LIMIT);
  assert.ok(long.endsWith("x (kopia)"));
  assert.equal([...copyName("😀".repeat(NAME_LIMIT), [])].length, NAME_LIMIT);
});
