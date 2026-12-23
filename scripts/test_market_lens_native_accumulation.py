#!/usr/bin/env python3
"""Offline regression coverage against the actual builder, including delayed releases."""
import contextlib
import importlib.util
import io
import json
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('builder', ROOT/'scripts/build_market_lens.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

def report(day, reconstructed=False, provisional=False):
    return {'date':day,'publication_cycle':{'is_final':not provisional},
            'reconstruction':{'is_reconstructed':reconstructed},
            'market_regime':{'overall':{'state':'Neutral'}},
            'top_catalysts':[{'rank':i,'event':f'Fed catalyst {i}','what_happened':'Fixture only'} for i in range(1,4)]}

assert builder.theme_from_text('Fed minutes retain restrictive outlook')=='fed_policy_path'
assert builder.theme_from_text('FOMC said policy remains restrictive')=='fed_policy_path'
assert builder.theme_from_text('Officials said the plan remains unchanged')!='ai_earnings'
assert builder.theme_from_text('AI服务器需求增长')=='ai_earnings'
assert builder.theme_from_text('Stocks traded higher')!='us_china_trade_controls'
assert builder.theme_from_text('Forward outlook toward rewards')!='geopolitics_energy'
# Regime colors must follow explicit editor labels, not literal-only equality.
for label, expected in [["Risk-off / reinflation plus dual-central-bank tightening","risk_off"],["Risk-off / synchronized-tightening watch","risk_off"],["Selective risk-on / rates remain restrictive","risk_on"],["Relief rally / BOJ event risk","risk_on"],["Weekend Event Risk / 5% yields versus oil relief","event_risk"],["Event Risk / Oil–Duration","event_risk"],["Neutral","neutral"],["历史重建 / 融资约束与需求韧性并存","unclassified"],["多重约束 / reconstructed conditional assessment","unclassified"]]:
    actual=builder.regime_code_from_label(label)
    assert actual==expected,(label,expected,actual)
lens_css=(ROOT/'docs/assets/market-lens.css').read_text(encoding='utf-8')
lens_js=(ROOT/'docs/assets/trends.js').read_text(encoding='utf-8')
lens_html=(ROOT/'docs/trends.html').read_text(encoding='utf-8')
assert '.regime-ribbon__cell--unclassified' in lens_css
assert '.lens-full-ribbon button.unclassified' in lens_css
assert '.signal-cell--unknown' in lens_css and 'signal-cell--unknown' in lens_js
assert 'legend-unclassified' in lens_html and '下划线：原生日报' in lens_html

with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp)
    builder.HISTORY_DIR=base/'history';builder.HISTORY_DIR.mkdir()
    builder.DAILY_DIR=base/'daily';builder.DAILY_DIR.mkdir()
    builder.OUT_DIR=base/'out';builder.OUT_DIR.mkdir()
    builder.VERIFIED_EVENTS_PATH=base/'events.json'
    builder.ARCHIVE_PATH=base/'archive.json'
    dates=[(date(2026,8,22)+timedelta(days=i)).isoformat() for i in range(40)]
    for sid in builder.SERIES:
        # Latest equity session precedes all other providers' last release.
        rows=dates if sid in {'NASDAQCOM','SP500'} else dates[:-1]
        (builder.HISTORY_DIR/f'{sid}.csv').write_text('observation_date,'+sid+'\n'+''.join(f'{day},{100+i}\n' for i,day in enumerate(rows)))
    for day,reconstructed,provisional in [(dates[15],False,False),(dates[25],False,False),(dates[26],True,False),(dates[27],False,True)]:
        (builder.DAILY_DIR/f'{day}.json').write_text(json.dumps(report(day,reconstructed,provisional)))
    builder.ARCHIVE_PATH.write_text(json.dumps({'entries':[{'date':d} for d in (dates[15],dates[25],dates[26])]}))
    with contextlib.redirect_stdout(io.StringIO()):builder.build(refresh=False)
    data=json.loads((builder.OUT_DIR/'rolling-30d.json').read_text())
    for theme in data['persistent_themes']:
        unique={d['date'] for d in data['days'] if any(c['theme_id']==theme['theme_id'] for c in d['catalysts'])}
        assert theme['days_in_top3']==len(unique)
    native=[d['date'] for d in data['days'] if d['source_mode']=='native_daily']
    assert native==[dates[15],dates[25]],native
    assert next(d for d in data['days'] if d['date']==dates[26])['source_mode']=='reconstructed_daily'
    assert next(d for d in data['days'] if d['date']==dates[27])['source_mode']=='objective_market_reconstruction'
    last=data['days'][-1]
    assert last['data_quality']['status']=='partial',last
    assert len(last['catalysts'])==2,last
    assert last['regime_code']=='unavailable',last
    assert last['signals']['rates']=='?' and last['signals']['liquidity']=='?'
    assert data['coverage']['native_daily_days']==2
    assert data['coverage']['reconstructed_daily_days']==1
    assert data['coverage']['partial_days']==1
    # Three ranked proxies do not mean full macro observation coverage.
    vix=builder.HISTORY_DIR/'VIXCLS.csv'
    vix.write_text(vix.read_text()+f'{dates[-1]},150\n')
    with contextlib.redirect_stdout(io.StringIO()):builder.build(refresh=False)
    last=json.loads((builder.OUT_DIR/'rolling-30d.json').read_text())['days'][-1]
    assert len(last['catalysts'])==3 and last['data_quality']['status']=='partial'
    assert last['regime_code']=='unavailable'
    # A historical editorial edition cannot borrow a later same-date cash close.
    latest_report=report(dates[-1],reconstructed=True)
    latest_report['market_tape']=[{'asset':'DXY','change_1d':'+1.0%'},{'asset':'Brent','change_1d':'+2.0%'}]
    (builder.DAILY_DIR/f'{dates[-1]}.json').write_text(json.dumps(latest_report))
    archived=json.loads(builder.ARCHIVE_PATH.read_text());archived['entries'].append({'date':dates[-1]});builder.ARCHIVE_PATH.write_text(json.dumps(archived))
    with contextlib.redirect_stdout(io.StringIO()):builder.build(refresh=False)
    confirmation=json.loads((builder.OUT_DIR/'rolling-30d.json').read_text())['cross_asset_confirmation']
    assert not confirmation['confirming'] and not confirmation['diverging']
    # Explicit native themes outrank keyword heuristics; a weekend event cannot
    # be confirmed by the preceding cash session.
    lead_day=dates[-1]
    previous_day=dates[-2]
    latest_report=report(lead_day)
    latest_report['top_catalysts']=[
        {'rank':1,'event':'Refinery incident','what_happened':'Fixture only','theme_id':'geopolitics_energy',
         'status':'Market Reporting','event_time_et':lead_day,'direction':'混合'},
        {'rank':2,'event':'Index reconstitution','theme_id':'market_structure'},
        {'rank':3,'event':'PCE and GDP','theme_id':'inflation_rates'}]
    latest_report['market_tape']=[
        {'asset':'Nasdaq Composite','as_of':previous_day,'change_1d':'+1.92%','sources':['S01']},
        {'asset':'VIX','as_of':previous_day,'change_1d':'-14.67%','sources':['S01']},
        {'asset':'UST 10Y','as_of':previous_day,'change_1d':'-1bp','sources':['S01']}]
    (builder.DAILY_DIR/f'{lead_day}.json').write_text(json.dumps(latest_report))
    with contextlib.redirect_stdout(io.StringIO()):builder.build(refresh=False)
    updated=json.loads((builder.OUT_DIR/'rolling-30d.json').read_text())
    assert [c['theme_id'] for c in updated['days'][-1]['catalysts']]==['geopolitics_energy','market_structure','inflation_rates']
    assert updated['days'][-1]['dominant_theme_id']=='geopolitics_energy'
    confirmation=updated['cross_asset_confirmation']
    assert not confirmation['confirming'] and not confirmation['diverging'],confirmation
    assert any(x.get('reason')=='观测早于事件' for x in confirmation['unavailable']),confirmation
    assert '仅作观察基线' in confirmation['interpretation_note']
    assert builder.observation_timing_issue({'status':'Confirmed Upcoming','event_time_et':lead_day},lead_day)=='催化剂尚未发生'
    assert builder.observation_timing_issue({'status':'Released/Occurred','event_time_et':previous_day},lead_day) is None
    assert builder.observation_timing_issue({'event_time_et':lead_day},None)=='观测日期无法核实'
    assert builder.catalyst_theme({'theme_id':'not_registered','event':'FOMC decision'},'native_daily')=='fed_policy_path'
    assert builder.catalyst_theme({'theme_id':'geopolitics_energy','event':'FOMC decision'},'reconstructed_daily')=='fed_policy_path'
    # A bearish trade-policy catalyst must agree with falling equities and rising VIX.
    latest_report['top_catalysts'][0].update(theme_id='china_trade_policy',direction='偏空',event_time_et=lead_day)
    latest_report['market_tape']=[
        {'asset':'Nasdaq Composite','as_of':lead_day,'change_1d':'-1.08%'},
        {'asset':'S&P 500','as_of':lead_day,'change_1d':'-0.42%'},
        {'asset':'VIX','as_of':lead_day,'change_1d':'+2.06%'},
        {'asset':'US 2Y','as_of':lead_day,'change_1d':'+5bp'},
        {'asset':'US 10Y','as_of':lead_day,'change_1d':'+4bp'}]
    (builder.DAILY_DIR/f'{lead_day}.json').write_text(json.dumps(latest_report))
    with contextlib.redirect_stdout(io.StringIO()):builder.build(refresh=False)
    confirmation=json.loads((builder.OUT_DIR/'rolling-30d.json').read_text())['cross_asset_confirmation']
    assert {x['series_id'] for x in confirmation['confirming']}=={'NASDAQCOM','SP500','VIXCLS'},confirmation
    assert not confirmation['diverging'],confirmation
    # Mixed inflation/rates does not inherit a bullish equity template; retain
    # both observable yield legs without claiming a directional prediction.
    latest_report['top_catalysts'][0].update(theme_id='inflation_rates',direction='混合')
    (builder.DAILY_DIR/f'{lead_day}.json').write_text(json.dumps(latest_report))
    with contextlib.redirect_stdout(io.StringIO()):builder.build(refresh=False)
    confirmation=json.loads((builder.OUT_DIR/'rolling-30d.json').read_text())['cross_asset_confirmation']
    assert not confirmation['confirming'] and not confirmation['diverging'],confirmation
    assert 'US 2Y Treasury Yield +5bp' in confirmation['interpretation_note'],confirmation
    assert 'US 10Y Treasury Yield +4bp' in confirmation['interpretation_note'],confirmation
print('MARKET LENS REGRESSION PASSED — native accumulation, provisional exclusion, historical provenance, delayed releases')

# Explicit proxy evidence, native exclusion, future-session rejection and cache isolation.
from lens_history_support import editorial_direction, merge_history, historical_proxy
assert editorial_direction('↔ range')=='↔'
assert editorial_direction('↕ mixed')=='↕'
assert editorial_direction('unknown')=='?'
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp);target=base/'docs/data/trends';target.mkdir(parents=True)
    (target/'historical-series-supplement.json').write_text(json.dumps({'series':{'SP500':{'points':[{'date':'2026-10-01','value':100,'source_url':'https://example.test/source'},{'date':'2026-10-02','value':101,'source_url':'https://example.test/source'}]}}}))
    result=merge_history(base,'SP500',[{'date':'2026-10-01','value':99}])
    assert [x['value'] for x in result]==[99,101],result
    (target/'historical-proxy-policy.json').write_text(json.dumps({'dates':['2026-10-02']}))
    r={'date':'2026-10-02','reconstruction':{'is_reconstructed':True},'market_tape':[]}
    for name,delta in [('S&P 500',1),('Nasdaq Composite',2),('VIX',-1),('DXY',-0.5),('UST 10Y',-3),('Brent',-2)]:
        r['market_tape'].append({'asset':name,'as_of':'2026-10-01 close','change_1d':f'{delta:+}%', 'sources':['S01']})
    proxy=historical_proxy(base,r)
    assert proxy['regime_code']=='risk_on' and all(v!='?' for v in proxy['signals'].values()),proxy
    assert proxy['signals']['earnings']=='↑' and proxy['signals']['liquidity']=='↑'
    r['market_tape'][0]['as_of']='2026-10-02 close'
    proxy=historical_proxy(base,r);assert proxy['regime_code']=='unclassified' and proxy['signals']['growth']=='?'
    r['reconstruction']['is_reconstructed']=False
    assert historical_proxy(base,r) is None
print('HISTORICAL PROXY REGRESSION PASSED — explicit sources, native exclusion, no future close, no overwrite or unknown-as-neutral')

# Chinese descriptions must remain distinct from missing information.
assert builder.PHRASES['rates']['折现率压力增加']=='↑'
assert builder.PHRASES['growth']['消费需求分化']=='↕'
assert builder.PHRASES['earnings'].get('盈利预测未核','?')=='?'
fixture={'date':'2026-12-18','market_tape':[{'asset':'S&P 500','as_of':'2026-12-17 16:00 EST','sources':['S01']}]}
assert builder.close_session(fixture)=='2026-12-17'
fixture['market_tape'][0]['as_of']='2026-12-18'
assert builder.close_session(fixture) is None

with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'signal-evidence.json'
    row=dict(metric='growth',dates=['2026-12-05'],published='2026-12-05T00:59:00Z',
             direction='↑',title='test',basis='test',text='test',url='https://example.org/source')
    f.write_text(json.dumps({'records':[row]}))
    assert builder.load_signal_evidence(f)[('2026-12-05','growth')]['direction']=='↑'
    for bad in ([row,row],[dict(row,published='2026-12-05T01:01:00Z')],
                [dict(row,published='2026-12-05')],[dict(row,url='')],[dict(row,direction='?')]):
        f.write_text(json.dumps({'records':bad}))
        try: builder.load_signal_evidence(f)
        except ValueError: pass
        else: raise AssertionError('Invalid or time-inconsistent evidence accepted')
print('Supplemental evidence: duplicate, cutoff, provenance and direction checks passed')
