# Norundria Skins

Skiny NPC serwera Norundria (mod CustomNPC). Pliki dodaje program
[Norundria_skins_system](https://github.com/mikoslaf/Norundria_skins_system).

## Zasada: tylko dodawanie

Raz dodanego skina **nie wolno usunąć ani podmienić**, bo link do niego może być użyty w grze.

- Automat (strażnik w GitHub Actions) przywraca usunięte i zmienione pliki.
- Historii tego repozytorium nie da się przepisać.

## Układ plików

```
skins/<folder>/<nazwa>--<id>.png   skin; w pliku zapisane są nazwa, model, data, autor i źródło
skins/.hidden/<id>.json            skin ukryty w galerii (plik i link zostają)
```

`<id>` to skrót pikseli obrazu, więc ten sam skin ma zawsze ten sam identyfikator.

## Link do gry

```
https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/<folder>/<nazwa>--<id>.png
```
