# msqr — MyMultiSport offline QR utilita

CLI nástroj, který z **dříve platného** textu QR kódu virtuální karty MyMultiSport
(Benefit Systems) vygeneruje nový text přerazítkovaný na zvolený čas.

Nástroj vznikl reverzním rozborem oficiální aplikace *My MultiSport*
(`pl.benefitsystems.multisport.mymultisport`, .NET MAUI). Logiku generování kódu
obsahuje třída `VisitCodeGenerator` v assembly `Bsi.App.Mobile.dll`.

> Určeno pro vzdělávací účely a analýzu vlastní karty. Použití k obcházení
> ověřování na sportovištích může být v rozporu s podmínkami služby i se zákonem.
> Za použití nese odpovědnost uživatel.

## Jak to funguje

Aplikace skládá QR kód **plně offline** — ke složení nepotřebuje síť, jen data
uložená lokálně po přihlášení a aktuální čas. Výsledný text má tvar
(části oddělené `.`, zakončené `:`):

```
{windId:2}{cardServiceId}.{dotNetSekundy}.{guid48}.{kodZeme}.{flag}.{b64digits}:
```

| Pole | Význam |
|------|--------|
| `windId` | 2místné ID země |
| `cardServiceId` | ID karty / služby |
| `dotNetSekundy` | `floor(UtcNow.Ticks / 1e7)` — celé sekundy od 0001-01-01 UTC |
| `guid48` | GUID instalace: 16 bajtů `Guid.ToByteArray()`, každý jako 3 číslice |
| `kodZeme` | znaky kódu země, každý jako 3 číslice |
| `flag` | 1 = použit čas serveru, 0 = čas zařízení |
| `b64digits` | `base64(D)`, každý znak jako 3 číslice |

kde `D = GUID_instalace (16 B) XOR (čas v ticcích jako int64 little-endian, dvakrát)`.

### Proč lze kód přegenerovat

`D` **není kryptografický podpis**. GUID instalace i časové razítko jsou v QR
kódu v otevřené podobě, takže `D` je z nich plně dopočitatelné. V kódu není žádný
skrytý tajný klíč. Z jednoho platného kódu lze tedy odvodit platný kód pro
libovolný čas. Jediná reálná ochrana je na straně serveru: GUID instalace je
navázán na konkrétní kartu a server kontroluje čerstvost času (okno
`QrCodeRefreshTime`).

## Použití

```bash
# nový kód pro aktuální čas
python3 msqr.py "STARY_QR_TEXT"

# pro konkrétní čas (ISO; bez offsetu se bere jako UTC)
python3 msqr.py --at "2026-11-28T10:30:00+01:00" "STARY_QR_TEXT"

# rozbor vstupního kódu na položky (+ ověření D = GUID XOR čas)
python3 msqr.py --inspect "STARY_QR_TEXT"

# vstup přes stdin
echo "STARY_QR_TEXT" | python3 msqr.py
```

Volitelně `--flag 0|1` přepíše příznak zdroje času (jinak se zachová ze vstupu).

Výstupem je pouze textový řetězec. Do QR obrázku ho zakóduje libovolný nástroj,
např.:

```bash
python3 msqr.py "STARY_QR_TEXT" | qrencode -o kod.png
```

## Požadavky

Python 3.9+ (pouze standardní knihovna).

## Licence

MIT
