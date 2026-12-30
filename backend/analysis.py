"""Basit karşılaştırma modeli. Aynı günün sonuçları modele giremez."""

from math import exp


def forecast(home, away, prior):
    rates = []
    for phase in ("ft", "ht"):
        games = [
            m
            for m in prior
            if isinstance(m.get("score"), dict)
            and isinstance(m["score"].get(phase), list)
            and len(m["score"][phase]) == 2
            and all(isinstance(v, int) and v >= 0 for v in m["score"][phase])
        ]
        a = [m for m in games if m["team1"] == home][-10:]
        b = [m for m in games if m["team2"] == away][-10:]
        if min(len(a), len(b)) < 5:
            if phase == "ft":
                return None
            break

        def rate(idx):
            total = lambda rows: sum(m["score"][phase][idx] for m in rows)
            mean = total(games) / len(games)
            smooth = lambda rows: (total(rows) + 8 * mean) / (len(rows) + 8)
            return smooth(a) * smooth(b) / mean if mean else 0.0

        rates.append([rate(0), rate(1)])

    def distribution(rate):
        p = [exp(-rate)]
        for n in range(1, 31):
            p.append(p[-1] * rate / n)
        return p

    def matrix(pair):
        return [
            (h, k, x * y)
            for h, x in enumerate(distribution(pair[0]))
            for k, y in enumerate(distribution(pair[1]))
        ]

    def best(rows):
        i, j, p = max(rows, key=lambda t: t[2])
        return f"{i}-{j}"

    rows = matrix(rates[0])
    p = [sum(v for i, j, v in rows if (i > j) - (i < j) == r) for r in (1, 0, -1)]
    return dict(
        model="poisson-v1",
        ms=best(rows),
        iy=best(matrix(rates[1])) if len(rates) > 1 else None,
        prob=[round(x, 4) for x in p],
    )


def describe(m):
    if m["conflict"]:
        return "Kaynaklar uyuşmuyor · Analiz durduruldu"
    f = m.get("forecast")
    if f:
        return (
            "İY "
            + (f["iy"] or "—")
            + "  ·  MS "
            + f["ms"]
            + "  ·  1/X/2  "
            + " / ".join(f"%{round(v*100)}" for v in f["prob"])
        )
    if m.get("stats"):
        names = {
            "Shots on Target": "İsabetli şut",
            "Shots off Target": "İsabetsiz şut",
            "Corners": "Korner",
            "Dangerous Attacks": "Tehlikeli atak",
            "Attacks": "Atak",
            "Ball Possession": "Topa sahip olma %",
            "Yellow Cards": "Sarı kart",
            "Red Cards": "Kırmızı kart",
            "Total Shots": "Şut",
            "Expected Goals": "xG",
            "Blocked Shots": "Engellenen şut",
            "Offsides": "Ofsayt",
            "Fouls": "Faul",
            "Big Chances": "Net fırsat",
            "Big Chances Missed": "Kaçan net fırsat",
            "Goalkeeper Saves": "Kaleci kurtarışı",
            "Saves": "Kurtarış",
            "Total Passes": "Toplam pas",
            "Accurate Passes": "İsabetli pas",
            "Pass Accuracy": "Pas isabeti %",
            "Crosses": "Orta",
            "Successful Crosses": "Başarılı orta",
            "Key Passes": "Kilit pas",
            "Tackles": "Top kapma",
            "Interceptions": "Pas arası",
            "Clearances": "Uzaklaştırma",
            "Duels Won": "Kazanılan mücadele",
            "Aerial Duels Won": "Kazanılan hava topu",
            "Shots Inside Box": "Ceza sahası içi şut",
            "Shots Outside Box": "Ceza sahası dışı şut",
            "Hit Woodwork": "Direkten dönen",
            "Free Kicks": "Serbest vuruş",
            "Goal Kicks": "Aut",
            "Throw Ins": "Taç",
            "Penalties": "Penaltı",
            "Substitutions": "Oyuncu değişikliği",
            "Expected Assists": "xA",
            "Touches in Opposition Box": "Rakip ceza sahasında topla buluşma"
        }
        return "   ·   ".join(f"{names.get(k,k)} {a:g}–{b:g}" for k, (a, b) in m["stats"].items())
    return ""
