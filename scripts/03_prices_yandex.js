(async () => {
  const DATES = { wd: ['2027-01-20', '2027-01-21'], we: ['2027-01-23', '2027-01-24'], su: ['2027-07-17', '2027-07-18'] };
  // Типы объектов: всё, кроме квартир, загородных домов и таунхаусов (частная посуточная аренда)
  const ATOMS = ['rubric_id:HOTEL', 'rubric_id:SANATORIUM', 'rubric_id:RESORT', 'rubric_id:HOSTEL',
    'rubric_id:TOURIST_CAMP', 'rubric_id:CAMPING_AREA', 'rubric_id:GLAMPING_AREA', 'rubric_id:GUEST_HOUSE'];
  const base = performance.getEntriesByType('resource').map(e => e.name)
    .filter(u => u.includes('/api/hotels/searchHotels')).pop();
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  const pick = (h, key, checkin) => {
    const x = h.hotel, of = (h.offers || [])[0];
    return {
      date_key: key, checkin, permalink: x.permalink, name: x.name, type: x.category?.name,
      ytype: x.category?.hotelType, stars: x.stars, rating: x.rating, reviews: x.totalTextReviewCount,
      address: x.address, lat: x.coordinates?.lat, lon: x.coordinates?.lon,
      fsa: x.fsaInfo?.registryId || null, price: of ? of.price?.value : null,
      freeCancel: of ? of.cancellationInfo?.hasFreeCancellation : null, room: of ? of.name : null,
    };
  };

  async function collect(key, ci, co) {
    const out = [];
    const u = new URL(base);
    u.searchParams.set('checkinDate', ci); u.searchParams.set('checkoutDate', co);
    u.searchParams.delete('context'); u.searchParams.delete('filterAtoms');
    ATOMS.forEach(a => u.searchParams.append('filterAtoms', a));
    u.searchParams.set('navigationToken', '0'); u.searchParams.set('startSearchReason', 'mount');
    u.searchParams.set('pollEpoch', '0'); u.searchParams.set('searchId', crypto.randomUUID());
    let ctx = null, pages = 0;
    while (pages < 70) {
      let d, it = 0;
      // опрос, пока партнёры не вернут все цены по странице
      while (true) {
        u.searchParams.set('pollIteration', String(it));
        if (ctx) u.searchParams.set('context', ctx);
        d = (await (await fetch(u)).json()).data;
        ctx = d.context;
        if (d.offerSearchProgress?.finished || it >= 10) break;
        it++; await sleep(1500);
      }
      d.hotels.forEach(h => out.push(pick(h, key, ci)));
      pages++;
      const next = d.navigationTokens?.nextPage;
      if (!next) break;
      u.searchParams.set('navigationToken', next); u.searchParams.set('startSearchReason', 'navigationToken');
      await sleep(1000);
    }
    console.log(key, 'страниц:', pages, 'объектов с ценой:', out.length);
    return out;
  }

  let rows = [];
  for (const [k, [ci, co]] of Object.entries(DATES)) rows = rows.concat(await collect(k, ci, co));
  const cols = Object.keys(rows[0]);
  const esc = v => { v = v == null ? '' : String(v); return /[;"\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
  const csv = '﻿' + [cols.join(';'), ...rows.map(r => cols.map(c => esc(r[c])).join(';'))].join('\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  a.download = 'hotels_LO_prices_yandex.csv'; a.click();
})();
