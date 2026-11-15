"""Rebuild the deliberately hypothetical presentation scenario, never live data."""
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.opportunities import OpportunityReport, decision_for, select_candidate
from shared.contracts import JudgeReview, BudgetFigures, AnalystResult
from shared.scoring import summarize_scores, outcome_for

BRIEF = 'cottage-demo-brief'
REAL_SOURCES = [
    {'id':'supplier-lila','title':'Drevodom Zvolen: LILA, 82,5 m²; cenník stupňov rozostavanosti (nedatované, overené 15.11.2026)', 'url':'https://drevodomzvolen.sk/projekty-domov/lila/'},
    {'id':'supplier-scope','title':'Drevodom Zvolen: čo obsahuje cena a čo treba pripočítať (overené 15.11.2026)', 'url':'https://drevodomzvolen.sk/drevostavby/cena/'},
    {'id':'np-dark-sky','title':'NP Poloniny: Park tmavej oblohy, vyhlásenie 3.12.2010 (overené 15.11.2026)', 'url':'https://www.nppoloniny.sk/sprava-np-2/park-tmavej-oblohy-poloniny/'},
    {'id':'np-season','title':'NP Poloniny: Ubytovanie; zverejnené obdobie 1.5.-30.10. (overené 15.11.2026)', 'url':'https://www.nppoloniny.sk/ubytovanie-2/'},
]

def result(role, summary, points, assumptions, missing, sources, verdict='positive'):
    return dict(role=role, availability='ok',error=None,summary=summary,verdict=verdict,
                key_points=points,assumptions=assumptions,missing_data=missing,source_ids=sources)


def build():
    doc=json.loads((ROOT/'examples/opportunities.json').read_text())
    request=doc['request']
    request.update(description='Zvýšiť kvalitu pobytového cestovného ruchu v Novej Sedlici, predĺžiť pobyt hostí a zapojiť miestne služby pri šetrnom využití prírody.',
                   goals=['Pobyty na 2-3 noci','Príjem pre miestnych poskytovateľov','Malá kapacita a šetrná prevádzka'])
    context=json.loads((ROOT/'data/cottage-context.json').read_text())
    context['sources'] += REAL_SOURCES + [dict(id=BRIEF,title='InvestAdvisor: modelové zadanie pre prezentačné demo, verzia 15.11.2026; hypotetické splnenie predpokladov, nie doklady z obce',url=None)]
    context['demand_notes'].append(dict(text='Iba v prezentačnom scenári sa predpokladá úspešné overenie trhu pre približne 100 predaných nocí celého objektu ročne pri priemernej cene 210 EUR. Neuskutočnili sa rozhovory ani rezervácie; ide o modelovú podmienku odporúčania.',kind='synthetic',source_ids=[BRIEF]))
    context['location_environment_notes'].append(dict(text='Iba v scenári predpokladáme vhodný už využívaný pozemok v zástavbe obce, právny prístup, technickú dostupnosť sietí a predbežnú priechodnosť prípravy. Žiadna parcela, vlastnícky list, súhlas ani povolenie nie sú v skutočnosti overené. Pôvodné medzery v reálnych podkladoch zostávajú platné.',kind='synthetic',source_ids=[BRIEF]))
    context['cost_notes'].append(dict(text='Modelový rozpočet chaty 240 000 EUR tvorí: príprava 12 000; základy 20 000; budova a vnútorné technológie 130 000; prípojky 18 000; vybavenie 18 000; exteriér 10 000; stavebná rezerva 22 000; prevádzková hotovosť 10 000 EUR. Hrubé plánovacie peňažné sumy bez uplatnenia odpočtu DPH; cenu a daňový režim dodávateľ nepotvrdil. Kúpa pozemku nie je zahrnutá.',kind='synthetic',source_ids=[BRIEF]))
    context['funding_notes'].append(dict(text='Len v scenári predpokladáme vlastné zdroje do 240 000 EUR, bez úveru a dotácie. Skutočný zostatok, uznesenie ani bankové potvrdenie neboli dodané. Náklady na pozemok sa modelovo neriešia, pretože sa predpokladá už dostupný pozemok.',kind='synthetic',source_ids=[BRIEF]))
    context['location_environment_notes'].append(dict(text='Park tmavej oblohy Poloniny bol vyhlásený 3.12.2010. Šetrné nočné osvetlenie zodpovedá jeho poslaniu. Tento všeobecný kontext neurčuje stavebnú prípustnosť parcely.',kind='observed',source_ids=['np-dark-sky']))
    context['cost_notes'].append(dict(text='Dodávateľ pri LILA (82,5 m², rodinný dom pre 4 osoby) publikuje skelet 37 500 EUR, uzavretú hrubú stavbu 52 500 EUR a variant s izoláciou panelov 57 000 EUR; holodom a dom na kľúč bez dosky sú na dohodu. Ide o kontrolu rozsahu, nie ponuku 8-lôžkovej chaty ani dôkaz celkového rozpočtu.',kind='observed',source_ids=['supplier-lila']))
    specs={c['id']:c for c in json.loads((ROOT/'data/demo-candidates.json').read_text())}
    common=['Uložené demo: analytické závery a skóre sú pripravené, nejde o práve vykonaný LLM beh.',
            'Vlastníctvo, siete a finančné krytie sú v tomto scenári splnené iba hypoteticky.']
    details={
      'cottage':[
        result('demand','Malá chata je v modelovom scenári najsilnejším variantom pre viacdňový pobyt, nie dôsledkom preukázaného nedostatku lôžok.',[
          'Odporúčaný produkt: jedna približne 80 m² chata pre najviac 8 hostí, prenajímaná ako celok na 2-3 noci; kapacita a dispozícia sú návrh a musí ich potvrdiť projektant.',
          'Cieľové skupiny sú turistické skupiny, rodiny a menšie cyklistické partie. Hypotéza: samostatná kuchynka, sušenie výstroja a uzamykateľné bicykle zvyšujú užitočnosť pobytu.',
          'Existencia miestnych zariadení potvrdzuje poskytovanie ubytovania. Historické výsledky verejného správcu však samy osebe nepotvrdzujú rast ani neuspokojený komerčný dopyt.',
          'Odlíšenie produktu má byť v prenájme celého objektu a lokálnych službách, nie v pretekoch o najnižšiu cenu. Bez merania rezervácií zostáva odlíšenie hypotézou.',
          'V modelovom základnom scenári 100 predaných nocí objektu znamená 27,4 % z 365 dní. Nejde o obsadenosť lôžok ani o predikciu z historických dát.',
          'Najprv otestovať dve ceny, pobyty mimo víkendov a záujem o mimosezónu; až potom navrhnúť kapacitu a investovať.'],
          common+['Scenár predpokladá úspešný test predaja približne 100 nocí pri 210 EUR za celý objekt; tento test sa nekonal.','Celoročná dostupnosť novej chaty je predpoklad. Zverejnená ponuka NP uvádza sezónu 1.5.-30.10.; výročná správa 2024 naopak hovorí o celoročnej prevádzke. Rozpor treba potvrdiť u prevádzkovateľa.'],
          ['Aktuálne komerčné ceny a mesačné obsadenosti.','Odmietnuté rezervácie, veľkosť skupín a ochota zaplatiť.','Overenie predaja aspoň jednej slabej sezóny a rozsahu dostupných dní.'],
          ['np-annual-2024','np-info-sedlica','np-season',BRIEF]),
        result('location','Preferujeme už využívanú časť Novej Sedlice s praktickým prístupom; konkrétne stavebné miesto nie je vybrané.',[
          'Reálna väzba na obec a nástupy na Kremenec a Riabu skalu robí Novú Sedlicu relevantným kandidátnym územím. Nejde o vyhodnotenie konkrétnej parcely.',
          'Posudzovaný koncept je v existujúcej zástavbe, s krátkou obsluhou a bez novej lesnej prístupovej cesty. Presnú pešiu vzdialenosť ani trasu systém nemeral.',
          'Voda, odpadové vody, energia, odvoz odpadu a servis musia byť riešené v jednom projekte. Infraštruktúra existujúceho infocentra nie je dôkazom dostupnosti na novom pozemku.',
          'Pred výstavbou: preveriť vlastníctvo a ťarchy, súlad zámeru s územným plánovaním, prístup aj v zime a požiadavky príslušných orgánov. Zoznam je plán preverenia, nie právne stanovisko.',
          'Odporúčané projektové opatrenia: tienené teplé osvetlenie, tichá prevádzka, minimum nových spevnených plôch a zabezpečený odpad. Vhodnosť musí potvrdiť miestne posúdenie.',
          'Horská poloha mimo obce je menej vhodná pre prvý malý projekt: Kyčera a Grófske chyžky ilustrujú logistiku a technické obmedzenia odľahlých zariadení.'],
          common+['V scenári sú právny prístup a základné technické riešenia dostupné; nie sú doložené skutočnými listinami.'],
          ['Parcelné číslo, vlastníctvo a ťarchy.','Kapacita a náklady sietí, voda a odpadové vody.','Vyjadrenia ochrany prírody, zimná dostupnosť, terén a geológia.'],
          ['np-info-sedlica','np-kycera','np-leopoldina','np-dark-sky',BRIEF]),
        result('economics','Pri modelovej cene 210 EUR a 100 predaných nociach má chata kladný prevádzkový prebytok; slabý scenár ukazuje tenkú rezervu.',[
          'Jednotkou predaja je noc celého objektu. Model nezamieňa hostí, prenocovania osôb, izbonoci a predané noci chaty.',
          'Základný scenár: 100 nocí × 210 EUR = 21 000 EUR ročne. Premenné náklady 25 % tržieb a fixné náklady 7 500 EUR dávajú 8 250 EUR pred dlhom, daňou a odpismi.',
          'Slabý scenár: 65 nocí × 180 EUR = 11 700 EUR, prevádzkový prebytok 1 275 EUR. Silný scenár: 135 × 240 EUR = 32 400 EUR, prebytok 16 800 EUR.',
          'Fixné náklady 7 500 EUR obsahujú správu 3 000, poistenie/administratívu 1 000, energie 1 500 a ročnú hotovostnú rezervu na obnovu 2 000 EUR. Nie je to EBITDA ani čistý zisk.',
          'Bod pokrytia prevádzky pri základnej cene je 48 predaných nocí: 7 500 / (210 × 0,75), zaokrúhlené nahor. Nekryje návratnosť vloženého kapitálu.',
          'Pomer 8 250 / 240 000 = 3,44 % a jednoduchá návratnosť približne 29,1 roka sú len mechanikou scenára; rast hodnoty, zostatková cena a financovanie sa nemodelujú.',
          'Miestny prínos: zadávať upratovanie, údržbu a doplnkové služby miestnym. Počet pracovných miest ani prírastok HDP nie sú odhadnuté.'],
          common+['ADR 180/210/240 EUR, počet nocí 65/100/135 a nákladové sadzby sú modelové, nie zistené ceny alebo predaj.','Model bez úveru a bez dotácie; turistický poplatok sa nezapočítava do tržby.'],
          ['Skutočné ceny energií, práce a upratovania.','Daňový režim prevádzkovateľa a prípadné financovanie.','Dopyt pod základným scenárom a rozsah veľkých opráv.'],
          ['np-annual-2024',BRIEF]),
        result('budget','Modelový rámec 240 000 EUR zahŕňa prípravu, vybavenie a dve odlišné rezervy; pozemok musí byť dostupný bez kúpy.',[
          'Zdola nahor zostavené náklady: príprava 12 000 + základy 20 000 + budova 130 000 + prípojky 18 000 + vybavenie 18 000 + exteriér 10 000 = 208 000 EUR.',
          'Stavebná rezerva 22 000 EUR predstavuje 10,6 % z 208 000 EUR. Ďalších 10 000 EUR je prevádzková hotovosť, nie druhá stavebná rezerva. Spolu 240 000 EUR.',
          'Pri dostupnom rozpočte 240 000 EUR je aritmetická finančná medzera nula. Po odložení rezerv nezostáva voľný rámec na kúpu pozemku.',
          'Jednotkový odhad samotnej budovy je 130 000 / 80 = 1 625 EUR/m²; celkový peňažný rámec je 3 000 EUR/m². Výpočty vychádzajú z modelových súm, nie z potvrdeného cenníka.',
          'Dodávateľský katalóg LILA pomáha odlíšiť skelet od hotového objektu. Jeho cenu hrubej stavby nemožno vydávať za celkovú cenu chaty.',
          'Všetky položky sú hrubé plánovacie peňažné sumy bez odpočtu DPH. Daňový režim, doprava, záručné podmienky a limity dodávky musia byť v reálnej ponuke potvrdené.',
          'Po vyčerpaní rezervy nemožno pokračovať automaticky; zmenšiť rozsah, navýšiť potvrdené zdroje alebo projekt zastaviť.'],
          common+['Pozemok sa nekupuje, zdroje sú vlastné a model nepoužíva grant. Nie je to overenie bankového krytia.'],
          ['Dve až tri porovnateľné cenové ponuky na rovnaký rozsah.','Pozemok, základové podmienky, presné dĺžky prípojok a daňový režim.','Potvrdenie dostupných peňazí a mesačný cash-flow prípravy.'],
          ['supplier-lila','supplier-scope',BRIEF]),
      ],
    }
    alternative_text={
      'parking':('12 parkovacích miest','65 000 EUR','Menej priamo podporuje viacdňový pobyt a potreba ďalších miest nebola zmeraná.','psk-parking-2025'),
      'toilets':('dve kabíny, jedna bezbariérová','45 000 EUR','Zlepšuje základný komfort; samotné hygienické zázemie má menší priamy vplyv na dĺžku pobytu.','bela-toilets-2026'),
    }
    for key,(scope,cost,why,source) in alternative_text.items():
        details[key]=[
          result('demand',why,[f'Modelový rozsah: {scope}.','Prínos sa má preveriť auditom existujúcej služby a sezónnym sčítaním návštevníkov.','Ubytovacie štatistiky nie sú dôkazom potreby ďalších parkovacích miest ani WC.','V modelovom scenári predpokladáme primeranú potrebu a pripraveného správcu; reálny prieskum neprebehol.'],common,['Sčítanie využitia počas silných aj slabých dní.','Audit aktuálnej ponuky a názory používateľov.'],[BRIEF]),
          result('location','V scenári sa uvažuje existujúci turistický nástup v obci, bez výberu skutočnej parcely.',['Preferovať už využívanú plochu a bezpečné prepojenie na turistický pohyb.','Overiť parcelu, prístup, odvodnenie alebo siete a povoľovacie podmienky.','Technická infraštruktúra porovnateľného projektu sa nesmie preniesť na nový pozemok.'],common,['Parcela a vlastníctvo.','Technický návrh, príslušné vyjadrenia a náklady obsluhy.'],[source,BRIEF]),
          result('economics','Hlavnou logikou je verejná služba, nie overený komerčný výnos.',['Príjmy z poplatkov, využitie a cena údržby nie sú zistené.','Bez prevádzkového rozpočtu nemožno vypočítať čistý zisk ani návratnosť.','Porovnateľná realizácia ukazuje funkčný typ služby; nepreukazuje jej lokálnu nevyhnutnosť.','V scenári sa predpokladá správca a ročné prevádzkové krytie; nejde o skutočný záväzok obce.'],common,['Cenová ponuka údržby a ročné krytie prevádzky.','Reálne využitie a prípadný cenník služby.'],[source,BRIEF],verdict='mixed'),
          result('budget',f'Modelový kapitálový rámec {cost} je pod dostupným rozpočtom; všetky sumy sú ilustračné.',['Rozpočet je rozdelený na prípravu, hlavné práce, technické súčasti a rezervu.','Zostávajúca časť spoločného rozpočtu sa nesmie automaticky považovať za úsporu ani financovanie ďalšieho projektu.','Súčty rámca a finančnú medzeru vypočítal backend.','Náklady na pozemok nie sú zahrnuté; podmienkou scenára je jeho dostupnosť bez kúpy.'],common,['Porovnateľné ponuky, režim DPH a cena pozemku.','Náklady celého životného cyklu.'],[BRIEF]),
        ]
    scores={
      'cottage':[8,9,8,9,9,8,8,8,9,9,8,8,10,9,9,9,7,9,9,8],
      'parking':[7,7,7,7,8,7,7,7,7,7,7,7,9,7,7,7,6,8,7,7],
      'toilets':[7,8,7,7,8,7,8,7,7,7,8,7,9,8,8,8,6,8,8,8],
    }
    reasons={
      'unmet_need':'V scenári predpokladáme overený záujem; skutočný test chýba.',
      'target_fit':'Navrhnutá služba zodpovedá cieľovej skupine modelového zadania.',
      'seasonality':'Mimosezónny predaj je hypotéza citlivostného modelu.',
      'differentiation':'Produkt má definované odlíšenie; trh ho musí overiť.',
      'access':'Právny a praktický prístup sú predpokladom scenára.',
      'utilities':'Technické riešenia sú modelovo dostupné, bez reálnej prípojnej zmluvy.',
      'environmental_fit':'Malá kapacita a šetrný návrh; posúdenie parcely chýba.',
      'site_feasibility':'Priechodná príprava je hypotetická; parcela nie je vybraná.',
      'investment_value':'Rozsah a položky sú konzistentné v modelovom rozpočte.',
      'operating_sustainability':'Scenár má správcu a nákladový rámec, nie skutočnú zmluvu.',
      'benefit_case':'Prínos je modelový a viazaný na cieľ zadania.',
      'downside_resilience':'Rezervy a slabý scenár odhaľujú prevádzkové riziko.',
      'capital_coverage':'Modelové vlastné zdroje pokrývajú modelovú investíciu.',
      'estimate_completeness':'Rozsah zahŕňa prípravu a rezervy; bez kúpy pozemku.',
      'funding_certainty':'Financovanie sa v scenári predpokladá, reálne potvrdenie chýba.',
      'contingency':'Samostatná stavebná rezerva a modelové prevádzkové krytie.',
      'evidence_strength':'Miestne verejné zdroje; projektové podmienky sú syntetické.',
      'cross_consistency':'Štyri pripravené analýzy používajú rovnaké vstupy a jednotky.',
      'delivery_readiness':'Definovaný rozsah, overovacie kroky a podmienky zastavenia.',
      'public_value':'Modelový prínos pre pobyt a miestne služby.',
    }
    rubric=json.loads((ROOT/'shared/rubric.json').read_text())
    for candidate in doc['candidates']:
        key=candidate['id']; report=candidate['report']
        report['context']=deepcopy(context);report['mode']='saved_demo';report['analysis_rounds']=1
        report['proposal'].update(location=request['location'],available_budget=request['available_budget'],goals=request['goals'],description=specs[key]['description']+'\nCieľ používateľa: '+request['description'])
        report['results']=details[key]
        candidate['cost_basis']=specs[key]['cost_basis']+' Rozpis je súčasťou PDF; v tomto scenári bez kúpy pozemku.'
        judge=JudgeReview(availability='ok',error=None,status='WARN',project_outcome='SUPPORT',
          summary='Odporúčané na ďalšiu prípravu výhradne pri modelových predpokladoch. Skóre je pripravené pre demo.',
          issues=[dict(role='all',severity='warning',message='Projektové podmienky a vysoké skóre sú hypotetické; reálne doklady neboli overené.')],
          limitations=['Bez modelových podmienok sa musí projekt hodnotiť znova.','Nejde o stavebné povolenie ani investičné schválenie.'],blockers=[],
          scores=[dict(criterion=criterion['id'],score=value,reasoning=reasons[criterion['id']],evidence_kind='assessment' if criterion['group']=='judge' else 'synthetic',source_ids=[] if criterion['group']=='judge' else [BRIEF]) for criterion,value in zip(rubric,scores[key])])
        summary=summarize_scores(judge,BudgetFigures.model_validate(report['budget_figures']),[AnalystResult.model_validate(r) for r in report['results']])
        report['judge_review']=judge.model_dump(mode='json');report['scoring']=summary.model_dump(mode='json')
        report['recommendation']=dict(outcome=outcome_for(summary),rationale=[
          'Najlepší súlad s cieľom viacdňového pobytu a miestnej spotreby.' if key=='cottage' else alternative_text[key][2],
          f'Modelový priemer {summary.average:.2f}/10 presahuje hranicu 7,00/10; predpoklady sú výslovne hypotetické.',
          'Schváliť iba ďalšiu prípravu a overenie trhu, parcely a cien; nie výstavbu.'],
          changes_or_next_steps=['Vybrať a preveriť parcelu a podmienky využitia.','Overiť dopyt a obstarať porovnateľné cenové ponuky.','Potvrdiť správcu, financovanie a prevádzkový rozpočet.'],limitations=common+['Pri nepotvrdení podmienok zaniká odporúčanie.'])
    parsed=[__import__('backend.opportunities',fromlist=['CandidateReport']).CandidateReport.model_validate(c) for c in doc['candidates']]
    doc.update(recommended_candidate_id=select_candidate(parsed),decision=decision_for(parsed),mode='saved_demo',
        rationale=['Odporúčaná je malá turistická chata: v modelovom scenári dosahuje najvyššie skóre a najlepšie plní cieľ viacdňového pobytu.',
                   'Parkovanie a hygienické zázemie zostávajú vhodnými podpornými variantmi; menší investičný náklad sám osebe neznamená vyšší prínos pre pobyt.',
                   'Všetky tri možnosti sú odporúčané iba na ďalšiu prípravu v hypotetickom scenári. Reálne zdroje poskytujú miestny kontext; nenahrádzajú projektové doklady.'],limitations=common)
    validated=OpportunityReport.model_validate(doc)
    (ROOT/'examples/opportunities-cottage-demo.json').write_text(validated.model_dump_json(indent=2)+'\n')
    print({c.id:c.report.scoring.average for c in validated.candidates})

if __name__=='__main__':build()
