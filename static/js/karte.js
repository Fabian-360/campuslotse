function erstelleKarte(frage) {
    const GEBAEUDE_POSITIONEN = {
        '1': [12.7, 35.4], '3': [23.2, 41.4], '4': [33.0, 33.1], '5': [33.7, 53.2], '6': [39.8, 33.1],
        '7': [40.5, 52.6], '8': [48.6, 36.6], '9': [49.0, 49.1], '10': [56.9, 31.3], '11': [57.7, 52.0],
        '12': [64.0, 30.1], '13': [64.6, 51.8], '14': [73.6, 33.4], '16': [83.8, 48.5], '20': [27.2, 87.6],
        '21': [34.0, 79.9], '22': [38.3, 85.2], '25': [58.3, 75.1], '26': [75.5, 82.8], '27': [65.5, 80.5],
        '28': [27.7, 30.1], '40': [78.8, 66.8], '41': [61.1, 56.8], 'bibliothek': [48.5, 82.2], 'hs1': [50.9, 58.2],
        'hs2': [46.9, 58.2], 'hs3': [47.6, 68.6], 'hs4': [51.3, 68.6], 'hs5': [61.0, 51.4]
    };

    function getName(schluessel) {
        if (schluessel === '3') return 'Mensa (Gebäude 3)';
        if (schluessel === '40') return 'Zentralgebäude (Gebäude 40)';
        if (schluessel === '20') return 'Sporthalle (Gebäude 20)';
        if (schluessel === '8') return 'Infoportal (Gebäude 8)';
        if (schluessel === '10') return 'Poststelle (Gebäude 10)';
        if (schluessel === '21') return 'Studio 21';
        if (schluessel === 'bibliothek') return 'Bibliothek';
        if (schluessel.startsWith('hs')) {
            return 'Hörsaal ' + schluessel.substring(2);
        }
        return 'Gebäude ' + schluessel;
    }

    function getPinText(schluessel) {
        if (schluessel === 'bibliothek') return 'B';
        if (schluessel.startsWith('hs')) return 'H' + schluessel.substring(2);
        return schluessel;
    }

    const text = frage.toLowerCase();
    const treffer = [];

    // Gebäude: "gebäude" + 1-2 Ziffern
    const gebaeudeRegex = /gebäude\s*(\d{1,2})/g;
    let match;
    while ((match = gebaeudeRegex.exec(text)) !== null) {
        const nummer = match[1];
        if (GEBAEUDE_POSITIONEN.hasOwnProperty(nummer)) {
            treffer.push({ schluessel: nummer, pos: match.index });
        }
    }

    // Hörsaal: "hörsaal" oder "hs" + Ziffer 1-5
    const hoersaalRegex = /(hörsaal|hs)\s*([1-5])/gi;
    while ((match = hoersaalRegex.exec(text)) !== null) {
        const nummer = match[2];
        const schluessel = 'hs' + nummer;
        if (GEBAEUDE_POSITIONEN.hasOwnProperty(schluessel)) {
            treffer.push({ schluessel: schluessel, pos: match.index });
        }
    }

    // Raumnummer: "c" + 1-2 Ziffern + "."
    const raumRegex = /c\s*(\d{1,2})\./g;
    while ((match = raumRegex.exec(text)) !== null) {
        const nummer = match[1];
        if (GEBAEUDE_POSITIONEN.hasOwnProperty(nummer)) {
            treffer.push({ schluessel: nummer, pos: match.index });
        }
    }

    // Wörter
    const woerter = [
        { wort: 'mensa', schluessel: '3' },
        { wort: 'bibliothek', schluessel: 'bibliothek' },
        { wort: 'zentralgebäude', schluessel: '40' },
        { wort: 'sporthalle', schluessel: '20' },
        { wort: 'infoportal', schluessel: '8' },
        { wort: 'poststelle', schluessel: '10' },
        { wort: 'studio 21', schluessel: '21' }
    ];

    woerter.forEach(w => {
        const idx = text.indexOf(w.wort);
        if (idx !== -1 && GEBAEUDE_POSITIONEN.hasOwnProperty(w.schluessel)) {
            treffer.push({ schluessel: w.schluessel, pos: idx });
        }
    });

    // Sortieren nach Position, doppelte entfernen, max 2 behalten
    treffer.sort((a, b) => a.pos - b.pos);
    const eindeutig = [];
    const gesehen = new Set();
    for (const t of treffer) {
        if (!gesehen.has(t.schluessel)) {
            gesehen.add(t.schluessel);
            eindeutig.push(t);
        }
    }
    const ziele = eindeutig.slice(0, 2);

    const container = document.createElement('div');
    container.className = 'ki-karte';

    const bildContainer = document.createElement('div');
    bildContainer.className = 'ki-karte-bild';

    const img = document.createElement('img');
    img.src = '/static/img/lageplan_sperrungen.jpg';
    img.alt = 'Lageplan Zentraler Campus mit aktuellen Sperrungen';

    bildContainer.appendChild(img);

    const legendeTeile = [];
    let pinNummer = 0;

    if (ziele.length === 2) {
        const [start, ziel] = ziele;
        const [leftStart, topStart] = GEBAEUDE_POSITIONEN[start.schluessel];
        const pinStart = document.createElement('span');
        pinStart.className = 'ki-pin ki-pin-start';
        pinStart.style.left = leftStart + '%';
        pinStart.style.top = topStart + '%';
        pinStart.textContent = getPinText(start.schluessel);
        bildContainer.appendChild(pinStart);
        legendeTeile.push('⚪ Start: ' + getName(start.schluessel));

        const [leftZiel, topZiel] = GEBAEUDE_POSITIONEN[ziel.schluessel];
        const pinZiel = document.createElement('span');
        pinZiel.className = 'ki-pin ki-pin-ziel';
        pinZiel.style.left = leftZiel + '%';
        pinZiel.style.top = topZiel + '%';
        pinZiel.textContent = getPinText(ziel.schluessel);
        bildContainer.appendChild(pinZiel);
        legendeTeile.push('🔴 Ziel: ' + getName(ziel.schluessel));
    } else if (ziele.length === 1) {
        const [left, top] = GEBAEUDE_POSITIONEN[ziele[0].schluessel];
        const pin = document.createElement('span');
        pin.className = 'ki-pin ki-pin-ziel';
        pin.style.left = left + '%';
        pin.style.top = top + '%';
        pin.textContent = getPinText(ziele[0].schluessel);
        bildContainer.appendChild(pin);
        legendeTeile.push('🔴 Ziel: ' + getName(ziele[0].schluessel));
    }

    legendeTeile.push('Blau schraffiert = gesperrt');
    legendeTeile.push('Rote Pfeile = Umleitung');

    const legende = document.createElement('p');
    legende.className = 'ki-karte-legende';
    legende.textContent = legendeTeile.join(' · ');

    const quelle = document.createElement('p');
    quelle.className = 'ki-karte-quelle';
    quelle.textContent = 'Quelle: Leuphana Universität Lüneburg, Lageplan mit Sperrungen';

    container.appendChild(bildContainer);
    container.appendChild(legende);
    container.appendChild(quelle);

    return container;
}