"""Offline, source-preserving investment dossiers. Never changes a decision.

Only the exact canonical cottage presentation fixture receives editorial demo
appendices. Arbitrary saved/live results export their own evidence and scores.
No model calls, browser dependency or remote font/image request is required.
"""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether, Flowable,
)

from backend.opportunities import OpportunityReport, CandidateId
from shared.rubric import CRITERIA

ROOT = Path(__file__).resolve().parents[1]
FONTS = Path(__file__).parent / 'assets/fonts'
pdfmetrics.registerFont(TTFont('Dossier', str(FONTS/'DejaVuSans.ttf')))
pdfmetrics.registerFont(TTFont('DossierBold', str(FONTS/'DejaVuSans-Bold.ttf')))
pdfmetrics.registerFontFamily('Dossier', normal='Dossier', bold='DossierBold', italic='Dossier', boldItalic='DossierBold')
INK=colors.HexColor('#172E2A'); GREEN=colors.HexColor('#316551')
MUTED=colors.HexColor('#5D6E67'); LIGHT=colors.HexColor('#EEF3EE')
GOLD=colors.HexColor('#BA8B41'); LINE=colors.HexColor('#D7E1D8')
WIDTH=A4[0]-96
ROLE_LABELS={'demand':'Dopyt','location':'Lokalita','economics':'Ekonomika','budget':'Rozpočet','judge':'Judge'}
DECISIONS={'ACCEPTED':'Odporúčané na ďalšiu prípravu','NOT_RECOMMENDED':'Zámer sa v tejto podobe neodporúča','INSUFFICIENT_EVIDENCE':'Rozhodnutie nie je možné dokončiť'}
KINDS={'observed':'Reálny podklad','synthetic':'Modelový vstup','assumed':'Predpoklad','assessment':'Posúdenie','unknown':'Neoverené'}
FILES={'cottage':'chata','parking':'parkovisko','toilets':'hygienicke-zazemie'}
SCENARIOS={'cottage_demo':'opportunities-cottage-demo.json','real_context':'opportunities.json','hypothetical':'opportunities-accepted.json'}


def snapshot_id(report: OpportunityReport) -> str:
    return sha256(json.dumps(report.model_dump(mode='json'),sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:12]


def is_cottage_demo(report: OpportunityReport) -> bool:
    if report.mode != 'saved_demo': return False
    canonical=OpportunityReport.model_validate_json((ROOT/'examples/opportunities-cottage-demo.json').read_text())
    return report == canonical


def money(value, currency='EUR'):
    if value is None: return 'Neznáme'
    return f'{value:,.0f}'.replace(',',' ')+' '+currency


def num(value, digits=2):
    return f'{value:.{digits}f}'.replace('.',',') if value is not None else 'Neznáme'


STYLES={
 'body':ParagraphStyle('body',fontName='Dossier',fontSize=9.0,leading=13.5,textColor=INK,spaceAfter=7),
 'small':ParagraphStyle('small',fontName='Dossier',fontSize=7.8,leading=11.4,textColor=MUTED,spaceAfter=5),
 'cell':ParagraphStyle('cell',fontName='Dossier',fontSize=8.0,leading=11.6,textColor=INK),
 'cellsmall':ParagraphStyle('cellsmall',fontName='Dossier',fontSize=7.0,leading=10,textColor=MUTED),
 'headcell':ParagraphStyle('headcell',fontName='DossierBold',fontSize=7.7,leading=11,textColor=colors.white),
 'h1':ParagraphStyle('h1',fontName='DossierBold',fontSize=25,leading=30,textColor=INK,spaceAfter=13),
 'h2':ParagraphStyle('h2',fontName='DossierBold',fontSize=12.5,leading=17,textColor=INK,spaceBefore=9,spaceAfter=7,keepWithNext=True),
 'kicker':ParagraphStyle('kicker',fontName='DossierBold',fontSize=8,leading=12,textColor=GREEN,spaceAfter=10),
 'intro':ParagraphStyle('intro',fontName='Dossier',fontSize=11,leading=16.5,textColor=MUTED,spaceAfter=14),
 'metric':ParagraphStyle('metric',fontName='DossierBold',fontSize=23,leading=30,textColor=GREEN),
 'cover':ParagraphStyle('cover',fontName='DossierBold',fontSize=35,leading=40,textColor=INK,spaceAfter=12),
}

def p(text,style='body',markup=False):
    text=str(text).replace('\u2011','-').replace('\u2013','-').replace('\u2014','-')
    return Paragraph(text if markup else escape(text),STYLES[style])


def table(headers,rows,widths=None,small=False):
    data=[[p(x,'headcell') for x in headers]]+[[p(x,'cellsmall' if small else 'cell') for x in row] for row in rows]
    t=Table(data,colWidths=widths or [WIDTH/len(headers)]*len(headers),repeatRows=1,hAlign='LEFT')
    commands=[('BACKGROUND',(0,0),(-1,0),GREEN),('VALIGN',(0,0),(-1,-1),'TOP'),
              ('LEFTPADDING',(0,0),(-1,-1),9),('RIGHTPADDING',(0,0),(-1,-1),9),
              ('TOPPADDING',(0,0),(-1,-1),4 if small else 8),('BOTTOMPADDING',(0,0),(-1,-1),4 if small else 8),
              ('LINEBELOW',(0,0),(-1,0),0.6,GREEN)]
    for index in range(1,len(data)):
        commands += [('BACKGROUND',(0,index),(-1,index),LIGHT if index%2 else colors.white),('LINEBELOW',(0,index),(-1,index),0.35,LINE)]
    t.setStyle(TableStyle(commands));return t


class ScoreBars(Flowable):
    def __init__(self,candidates):
        Flowable.__init__(self);self.candidates=candidates;self.width=WIDTH;self.height=116
    def draw(self):
        c=self.canv;start=155;barwidth=WIDTH-start-52
        for i,candidate in enumerate(self.candidates):
            y=87-i*34;average=candidate.report.scoring.average
            c.setFont('Dossier',9);c.setFillColor(INK)
            c.drawString(0,y+2,{'cottage':'Turistická chata','parking':'Záchytné parkovisko','toilets':'Hygienické zázemie'}[candidate.id])
            c.setFillColor(LIGHT);c.roundRect(start,y-2,barwidth,13,4,fill=1,stroke=0)
            if average is not None:
                c.setFillColor(GREEN if candidate.id=='cottage' else colors.HexColor('#88A18C'))
                c.roundRect(start,y-2,barwidth*average/10,13,4,fill=1,stroke=0)
            c.setStrokeColor(GOLD);c.setDash(2,2);x=start+barwidth*.7;c.line(x,y-5,x,y+14);c.setDash()
            c.setFont('DossierBold',10);c.setFillColor(INK);c.drawRightString(WIDTH,y+1,num(average))
        c.setFont('Dossier',7);c.setFillColor(MUTED);c.drawString(start,-1,'0');c.drawRightString(start+barwidth,-1,'10  |  hranica 7,00')


class Dossier:
    def __init__(self,comparison,candidate):
        self.comparison=comparison;self.candidate=candidate;self.report=candidate.report
        self.rich=is_cottage_demo(comparison)
        self.data=json.loads((ROOT/'data/pdf-dossier.json').read_text())
        self.story=[];self.section=0
        self.identifier=snapshot_id(comparison)
        self.generated=datetime.now(ZoneInfo('Europe/Bratislava')).strftime('%d.%m.%Y')
    def add(self,*items):self.story.extend(items)
    def text(self,text,style='body'):self.add(p(text,style))
    def heading(self,text):self.text(text,'h2')
    def bullets(self,items):
        for item in items:
            row=Table([[p('•','body'),p(item)]],colWidths=[12,WIDTH-12],hAlign='LEFT')
            row.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0),('TOPPADDING',(0,0),(-1,-1),0),('BOTTOMPADDING',(0,0),(-1,-1),1)]))
            self.add(row)
    def page(self,title,deck=None):
        self.section+=1
        self.add(PageBreak(),p(f'{self.section:02d} / INVESTIČNÝ DOSSIER','kicker'),p(title,'h1'))
        if deck:self.text(deck,'intro')
    def note(self,title,text):
        box=Table([[p(title,'h2')],[p(text,'small')]],colWidths=[WIDTH],hAlign='LEFT')
        box.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),LIGHT),('BOX',(0,0),(-1,-1),0.4,LINE),('LEFTPADDING',(0,0),(-1,-1),12),('RIGHTPADDING',(0,0),(-1,-1),12),('TOPPADDING',(0,0),(-1,0),3),('BOTTOMPADDING',(0,-1),(-1,-1),9)]))
        self.add(KeepTogether([Spacer(1,7),box,Spacer(1,9)]))
    def metrics(self,items):
        cells=[]
        for value,label in items:
            cells.append([p(value,'metric'),p(label,'small')])
        t=Table([cells],colWidths=[WIDTH/len(cells)]*len(cells),hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),LIGHT),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),12),('RIGHTPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),12),('BOTTOMPADDING',(0,0),(-1,-1),9)]));self.add(t,Spacer(1,15))
    def cover(self):
        r=self.report;chosen=self.comparison.recommended_candidate_id==self.candidate.id
        self.add(Spacer(1,27),p('INVESTADVISOR / ROZHODOVACÍ PODKLAD','kicker'),p(self.candidate.title,'cover'),p(r.proposal.location,'intro'),Spacer(1,8))
        self.text(DECISIONS[r.scoring.decision],'h2')
        self.text('Prioritný variant pre ďalšiu prípravu.' if chosen else 'Samostatne posúdený variant v spoločnom porovnaní.','intro')
        self.metrics([(num(r.scoring.average)+'/10','Priemer 20 kritérií'),(money(r.proposal.estimated_cost).replace(' EUR',' €'),'Modelový rámec' if self.rich else 'Dodaný odhad'),(num(r.budget_figures.budget_gap,0)+' €' if r.budget_figures.budget_gap is not None else 'Neznáme','Finančná medzera')])
        self.text('Tri možnosti. Jedno odôvodnené poradie.','h2');self.add(ScoreBars(self.comparison.candidates),Spacer(1,15))
        self.text('Účel dokumentu','h2')
        self.text('Vysvetliť výber variantu, podklady rozpočtu a lokality, závery štyroch analytikov, hodnotenie Judge a podmienky ďalšieho kroku. Dokument zachováva pôvodné zadanie a výsledok rozhodovacej brány.')
        self.note('Uložené prezentačné demo' if r.mode=='saved_demo' else 'Export živého výsledku',
          'Reálne verejné zdroje sú oddelené od modelových cien, scenárov a pripravených analytických textov. Vysoké skóre platí iba v hypoteticky doplnenom scenári; nie je dôkazom overenia pozemku, dopytu alebo financovania.' if self.rich else
          'Analýzy a skóre sú uloženým príkladom, nie práve vykonaným LLM posúdením.' if r.mode=='saved_demo' else
          'Export obsahuje poskytnuté analýzy a zdroje. Nepridáva hypotetické podklady ani nemení výsledok hodnotenia. Údaje neboli pri exporte nanovo overované.')
        self.text(f'Vydané {self.generated}  •  Snímka vstupov {self.identifier}  •  Verzia dokumentu {self.data["version"]}','small')
    def decision(self):
        self.page('Čo odporúčame a prečo','Rozhodnutie sa týka ďalšej prípravy zámeru. Neznamená objednávku stavby ani prísľub výnosu.')
        self.heading('Pôvodné zadanie');self.text(self.comparison.request.description)
        self.text('Ciele: '+('; '.join(self.comparison.request.goals) or 'Neuvedené'))
        self.text('Dostupný rozpočet: '+money(self.comparison.request.available_budget,self.comparison.request.currency))
        self.heading('Odôvodnenie tohto variantu');self.bullets(self.report.recommendation.rationale)
        self.add(table(['Variant','Skóre','Odhad','Výsledok'],[[c.title,num(c.report.scoring.average)+'/10',money(c.report.proposal.estimated_cost,c.report.proposal.currency),DECISIONS[c.report.scoring.decision]] for c in self.comparison.candidates],[147,53,85,WIDTH-285]))
        self.heading('Prečo nevyhrali ostatné varianty')
        self.bullets(self.comparison.rationale)
        if self.rich:
            self.note('Podmienky vysokého skóre','Model predpokladá dostupný pozemok bez kúpy, priechodnú prípravu, vlastné zdroje a správcu. Pre chatu navyše predpokladá úspešný test predaja. Tieto podmienky sú pripravenou časťou dema; neexistujú k nim overené listiny ani výsledky prieskumu.')
        self.text('Poradie nevyjadruje pravdepodobnosť úspechu. Hodnotenia sú pripravenostné úsudky; alternatívy nie sú položky jednej spoločnej investície.','small')
    def location_basis(self):
        self.page('Na základe čoho volíme lokalitu','Odporúčame kandidátne územie v obci. Presná parcela ani súradnice budúcej stavby nie sú určené.')
        self.heading('Väzba na účel projektu')
        self.text('Nová Sedlica je reálnym východiskom peších trás. Poloha existujúceho informačného strediska pomáha vysvetliť turistickú funkciu obce. Ide o územnú súvislosť, nie o GIS výpočet alebo potvrdenie dostupnosti konkrétneho pozemku. [np-info-sedlica]')
        self.add(table(['Posudzované umiestnenie','Predbežný záver','Dôvod / podmienka'],self.data['location_filters'],[155,110,WIDTH-265]))
        self.heading('Návrhové zásady pre malú chatu')
        self.bullets(['Uprednostniť už využívané územie pred novým zásahom do voľnej krajiny; súlad musí potvrdiť miestne preverenie.',
          'Zabezpečiť peší aj servisný prístup, zásobovanie, odvoz odpadu a núdzový zásah. Čas príchodu ani vzdialenosť neboli zmerané.',
          'Navrhnúť úsporné tienené osvetlenie a tichú prevádzku. Park tmavej oblohy je relevantný kontext pre spôsob návrhu. [np-dark-sky]'])
        self.note('Čo tento výber nedokazuje','Neboli preverované katastrálne údaje, vlastníctvo, stupne ochrany na konkrétnej parcele, kapacity prípojok, záplavové riziko ani základové pomery. Podmienky prístupu existujúcej chaty nie sú všeobecnými pravidlami pre celú obec.')
    def budget_basis(self):
        self.page('Na základe čoho odhadujeme rozpočet','Položkový model od rozsahu stavby k celkovému peňažnému rámcu. Všetky nižšie uvedené čiastky sú vlastné demo predpoklady.')
        rows=self.data['budgets'][self.candidate.id]
        self.add(table(['Položka','Model EUR','Čo suma pokrýva'],[[x,money(v),basis] for x,v,basis in rows]+[['SPOLU',money(sum(row[1] for row in rows)),'Hrubý plánovací rámec; bez kúpy pozemku.']],[133,83,WIDTH-216]))
        if self.candidate.id=='cottage':
            self.heading('Kontrola rozsahu cez reálny katalóg')
            self.text('LILA od Drevodom Zvolen má 82,5 m² a je určená pre 4 osoby. Zverejnený skelet stojí 37 500 EUR, uzavretá hrubá stavba 52 500 EUR a variant s izoláciou panelov 57 000 EUR. Hotový dom bez dosky je na dohodu. Tieto sumy nepreukazujú cenu našej 8-lôžkovej chaty. [supplier-lila]')
            self.text('Dodávateľ upozorňuje na ďalšie položky a individuálne požiadavky. Model preto oddelene obsahuje základy, prípojky a vybavenie; jednotkové ceny 1 625 EUR/m² za budovu a 3 000 EUR/m² celého rámca sú naše výpočty. [supplier-scope; cottage-demo-brief]')
        else:
            self.heading('Východisko odhadu')
            self.text(self.candidate.cost_basis)
            self.text('Reálny porovnateľný projekt potvrdzuje typ služby a potrebu technických súčastí; jeho úplná investičná cena nie je zistená. Rozpis je plánovací model, nie reprodukcia cudzieho rozpočtu.')
        self.note('Daňový režim a hranice odhadu','Sumy sú modelované ako hrubé plánovacie peňažné výdavky bez uplatnenia odpočtu DPH. Dodávateľ nepotvrdil rozsah, daň ani dopravu. Kúpa pozemku nie je zahrnutá. Pred realizáciou treba rovnaký rozsah oceniť porovnateľnými ponukami a doplniť všetky výluky.')
    def analyst(self,role):
        r=next(r for r in self.report.results if r.role==role)
        self.page('Analýza: '+ROLE_LABELS[role],r.summary)
        if r.availability!='ok':self.note('Analýza nie je dostupná',r.error or 'Chýba úspešne dokončená analýza.')
        self.heading('Podrobný záver analytika');self.bullets(r.key_points)
        # Demo provenance is shown on cover, not repeated as two boilerplate bullets on every page.
        assumptions=[x for x in r.assumptions if not self.rich or not x.startswith(('Uložené demo:','Vlastníctvo, siete'))]
        if assumptions:self.heading('Predpoklady');self.bullets(assumptions)
        self.heading('Čo sa nedalo overiť');self.bullets(r.missing_data or ['Analytik neuviedol ďalšie medzery; nejde o nezávislé potvrdenie úplnosti.'])
        self.text('Podklady: '+(', '.join('['+s+']' for s in r.source_ids) or 'Analytik neuviedol zdroje.'),'small')
    def history(self):
        self.page('Čo hovoria reálne miestne údaje','Údaje za rok 2024 patria trom konkrétnym zariadeniam verejného správcu. Nemajú predstavovať celú ponuku v Poloninách.')
        self.add(table(['Zariadenie','Hostia','Prenocovania','Tržba 2024'],[
          ['Kyčera','4','6','365,40 EUR'],['Grófske chyžky','106','221','4 502,50 EUR'],['Informačné stredisko','119','255','3 383,70 EUR'],['Spolu podľa správy','229','488','8 251,60 EUR']],[165,62,100,WIDTH-327]))
        self.text('Zdroj: výročná správa NP Poloniny 2024, vytvorená vo februári 2025, s. 40. Súčty sú prebraté zo správy. [np-annual-2024]','small')
        self.note('Nezhoda súčtu v zdroji','Jednotlivé riadky prenocovaní dávajú 6 + 221 + 255 = 482, ale správa uvádza spolu 488. Rozdiel 6 prenocovaní nie je vysvetlený. Zachovávame pôvodné riadky aj publikovaný súčet a nepoužívame ho na predikciu obsadenosti.')
        self.heading('Použiteľný signál')
        self.text('V území sa poskytuje ubytovanie. Existujúce zariadenia zároveň predstavujú konkurenciu a potenciálnych partnerov. Ich prevádzkové charakteristiky pomáhajú pri otázkach dostupnosti a obsluhy.')
        self.heading('Čo z tabuliek nemožno vyvodiť')
        self.bullets(['Prenocovania osôb nie sú predané noci celého objektu. Bez skutočných dostupných lôžkodní a jednotnej metodiky nepočítame obsadenosť.',
          'Tržba nie je zisk. Nie sú dodané náklady ani oprávnenie preniesť ekonomiku verejného zariadenia na súkromný produkt.',
          'Jeden rok troch prevádzok nepreukazuje trend, cenovú elasticitu ani neuspokojený dopyt po ďalších 8 lôžkach.'])
        self.note('Rozpor, ktorý treba preveriť','Správa za rok 2024 uvádza celoročnú prevádzku, kým webová ponuka ubytovania uvádza 1.5.-30.10. Môže ísť o rozdielne obdobie alebo režim; aktuálnu dostupnosť treba potvrdiť. Model novej chaty preto nesmie automaticky prevziať 365 predajných dní. [np-season; np-annual-2024]')
    def economics(self):
        model=self.data['financial_model'];fixed=sum(row[1] for row in model['fixed_costs']);variable=model['variable_cost_ratio']
        self.page('Ekonomika: tri scenáre využitia','Vstupy aj výsledky tejto strany sú modelové. Výpočet ukazuje citlivosť projektu, nie overenú prognózu predaja.')
        rows=[]
        for label,nights,price in model['scenarios']:
            revenue=nights*price;surplus=revenue*(1-variable)-fixed
            rows.append([label,str(nights),money(price),money(revenue),money(surplus)])
        self.add(table(['Scenár','Noci / rok','Cena / noc','Tržba / rok','Prebytok / rok'],rows,[85,70,90,110,WIDTH-355]))
        self.text('Jednotka: '+model['unit']+' Cena, počet nocí aj náklady sú hypotetické.','small')
        self.heading('Nákladové predpoklady')
        self.add(table(['Fixné ročné výdavky','Model EUR'],[[label,money(value)] for label,value in model['fixed_costs']]+[['Spolu',money(fixed)]],[WIDTH-110,110]))
        self.text('Premenné náklady: 25 % tržby spolu na upratovanie, pranie, spotrebu a predajné provízie. Ide o agregovaný model; reálne zmluvy a režim práce chýbajú.')
        self.heading('Reprodukovateľné výpočty')
        self.bullets(['Tržba = predané noci objektu × dosiahnutá cena; prebytok = tržba × 0,75 - 7 500 EUR.',
          'Bod pokrytia prevádzky = 7 500 / (210 × 0,75) = 47,62, teda aspoň 48 nocí. Nevytvára návrat vloženého kapitálu.',
          'Základný pomer prebytku k celému rámcu = 8 250 / 240 000 = 3,44 % ročne; jednoduchá návratnosť 29,1 roka. Ide o neúročenú mechaniku bez časovej hodnoty peňazí.',
          'Pri 65 nociach a 180 EUR ostáva len 1 275 EUR; slabá sezóna alebo veľká oprava môže výsledok obrátiť.'])
        self.text(model['limitations'],'small')
    def budget_stress(self):
        self.page('Rozpočet: čo sa stane pri zdražení','Rezerva na stavbu a hotovosť na prevádzku majú odlišný účel. Prevádzkovú hotovosť nepočítame dvakrát.')
        self.metrics([('208 000 €','Základ pred rezervami'),('22 000 €','Stavebná rezerva'),('10 000 €','Prevádzková hotovosť')])
        self.add(table(['Zmena základu','Náklad s hotovosťou','Vzťah k 240 000 EUR'],[
          ['Bez zmeny','208 000 + 22 000 + 10 000 = 240 000','Obe rezervy zachované.'],
          ['+10 % = 20 800 EUR','228 800 + 1 200 + 10 000 = 240 000','Stavebná rezerva klesne na 1 200 EUR.'],
          ['+20 % = 41 600 EUR','249 600 + 10 000 = 259 600','Po vyčerpaní stavebnej rezervy chýba 19 600 EUR.']],[120,195,WIDTH-315]))
        self.heading('Výluky a okamih nového posúdenia')
        self.bullets(['Kúpa pozemku nie je v rámci 240 000 EUR. Ak nie je dostupný bez kúpy, potrebuje vlastnú položku aj potvrdené financovanie.',
          'Dlhšia prípojka, náročnejšie základy, požiadavky na prístup alebo väčšia dispozícia pre 8 hostí môžu zmeniť cenu nezávisle od cien materiálov.',
          'Pri záväzných ponukách nad rámec sa neprehlasuje, že nulová pôvodná medzera znamená dostatok peňazí. Aktualizujú sa vstupy, výpočet a hodnotenie.',
          'Model predpokladá vlastné zdroje bez úveru a dotácie. Financovanie dlhom by vyžadovalo samostatný splátkový model a opätovné posúdenie.'])
        self.note('Odporúčané finančné pravidlo','Priebežne sledovať zmluvne objednané náklady, očakávané dokončenie a zostatok oboch rezerv. Bez krytia úplného rozsahu a rozbehu prevádzky nevydávať súhlas s realizáciou.')
    def scores(self):
        scores=self.report.judge_review.scores
        self.page('Bodovanie štyroch analýz','Každé kritérium má rovnakú váhu 1/20. Čísla sú úsudkom o pripravenosti, nie pravdepodobnosťou úspechu.')
        for group in ('demand','location','economics','budget'):
            self.heading(ROLE_LABELS[group]+'  /  '+num(self.report.scoring.group_averages.get(group))+'/10')
            items=[s for s in scores if CRITERIA[s.criterion]['group']==group]
            self.add(table(['Kritérium','Body','Zdôvodnenie a pôvod'],[[CRITERIA[s.criterion]['label'],str(s.score)+'/10',s.reasoning+' ['+KINDS[s.evidence_kind]+']'] for s in items],[151,48,WIDTH-199],small=True))
        self.text('Pri tomto deme sú projektové skóre označené ako modelové; reálne regionálne údaje samy osebe nevytvárajú vysoké hodnotenie. Úplné zdrojové ID sa zachovávajú vo vstupnom reporte.','small') if self.rich else None
    def judge(self):
        r=self.report
        self.page('Judge: kontrola a konečné rozhodnutie',r.judge_review.summary)
        self.add(table(['Vlastné kritérium Judge','Body','Zdôvodnenie'],[[CRITERIA[s.criterion]['label'],str(s.score)+'/10',s.reasoning] for s in r.judge_review.scores if CRITERIA[s.criterion]['group']=='judge'],[151,48,WIDTH-199]))
        self.heading('Deterministická rozhodovacia brána')
        self.bullets(r.scoring.reasons)
        self.text('Priemer = súčet 20 bodov / 20. Hranica je 7,00/10. Kritická prekážka, nepokryté náklady alebo závažná chyba zabraňujú prijatiu; chýbajúce rozhodujúce podklady môžu výsledok nechať nedokončený.')
        self.heading('Výhrady kontroly')
        self.bullets([issue.message for issue in r.judge_review.issues]+r.judge_review.limitations or ['Judge neuviedol výhrady. Neznamená to nezávislé projektové overenie.'])
        self.heading('Kritické prekážky')
        self.bullets(r.judge_review.blockers or ['V tomto hodnotenom scenári nie je zapísaná kritická prekážka. Skutočná absencia prekážok tým nie je overená.'])
        self.heading('Stav analýz')
        self.text(f'Počet analytických kôl: {r.analysis_rounds}. Dostupné analýzy: {sum(a.availability=="ok" for a in r.results)}/4. Judge: '+('dostupný' if r.judge_review.availability=='ok' else 'nedostupný')+'.')
        self.text('Režim: '+('Uložené demo; žiadne nové LLM volania pri exporte.' if r.mode=='saved_demo' else 'Živý výsledok; export nevyvoláva nové LLM posúdenie.'),'small')
    def gaps(self):
        self.page('Čo chýba a ako to overiť','Rozhodujúce medzery sú pomenované aj v priaznivom scenári. Modelové doplnenie podmienky nie je jej reálnym overením.')
        if self.rich and self.candidate.id=='cottage':
            self.add(table(['Oblasť','Dnešný stav','Zodpovednosť','Potrebný dôkaz'],self.data['validation'],[100,74,112,WIDTH-286],small=True))
        else:
            for analysis in self.report.results:
                self.heading(ROLE_LABELS[analysis.role]);self.bullets(analysis.missing_data or ['Bez ďalších výslovne uvedených medzier.'])
        self.heading('Hranice analytického postupu')
        self.bullets(['Export neuskutočňuje terénny prieskum, automatické overovanie zmlúv ani kontrolu stavebnej prípustnosti.',
          'Nie sú použité dáta Strava Metro, živé rezervácie, kataster ani presný dopravný model, ak nie sú výslovne dodané vo vstupnom reporte.',
          'Verejné weby majú rozdielne dátumy a rozsahy. Historické údaje sa nesmú označiť za aktuálny stav nového projektu.'])
    def risks(self):
        self.page('Riziká a ďalších 90 dní','Pracovný plán prípravy, nie garantovaný harmonogram povoľovania alebo otvorenia prevádzky.')
        self.add(table(['Riziko','Dopad','Čo sledovať / reakcia'],[[risk,impact,signal+'; '+action] for risk,impact,signal,action in self.data['risks']],[124,64,WIDTH-188],small=True))
        self.heading('Etapy prípravy')
        self.add(table(['Kedy','Výstup','Vlastník'],[[period,stage+': '+deliverable,owner] for period,stage,owner,deliverable in self.data['roadmap']],[78,WIDTH-198,120],small=True))
        self.note('Kedy sa odporúčanie ruší','Nepotvrdený právny prístup, nepriechodné technické riešenie, rozpočet nad potvrdenými zdrojmi alebo slabý výsledok testu dopytu znamenajú nové posúdenie: upraviť rozsah, zmeniť miesto v obci alebo zámer zastaviť.')
    def comparables(self):
        self.page('Podobné realizácie a prenositeľné skúsenosti','Reálne existujúce zariadenia a verejné projekty. Bez chýbajúcich údajov o investičnej cene nevytvárame cenový priemer.')
        for project in self.report.context.similar_projects:
            self.heading(project.title)
            self.text(project.location+'  |  '+('Investičná suma neznáma' if project.amount is None else money(project.amount,project.currency or 'EUR')+' ('+project.amount_type+')'),'small')
            self.text(project.text)
            self.text('Podklady: '+', '.join('['+s+']' for s in project.source_ids),'small')
        self.heading('Ako porovnanie používať')
        self.text('Porovnávame funkciu, kapacitu, prístup a technické riešenie. Cudzie povolenia, dotácie ani výsledky sa neprenášajú na náš projekt. Existencia služby nie je dôkazom potreby ďalšej rovnakej kapacity.','small')
    def generic_basis(self):
        self.page('Podklady rozpočtu a lokality','Export zachováva údaje konkrétneho výsledku. Nepripája ceny ani výhody iného prezentačného scenára.')
        self.heading('Na základe čoho odhadujeme rozpočet');self.text(self.candidate.cost_basis)
        self.bullets([note.text+' ['+', '.join(note.source_ids)+']' for note in self.report.context.cost_notes] or ['Rozpočtové podklady neboli dodané.'])
        self.heading('Na základe čoho posudzujeme lokalitu');self.text(self.report.context.region_summary.text)
        self.bullets([note.text+' ['+', '.join(note.source_ids)+']' for note in self.report.context.location_environment_notes])
        self.note('Aritmetika rozpočtu','Medzera = max(0, dodaný odhad - dostupný rozpočet). Pri neznámom vstupe zostáva medzera neznáma. Nulová medzera neoveruje správnosť nákladového odhadu ani skutočnú dostupnosť peňazí.')
    def sources(self):
        sources=self.report.context.sources
        chunks=[sources[i:i+7] for i in range(0,len(sources),7)] or [[]]
        for index,chunk in enumerate(chunks):
            self.page('Zdroje informácií'+(' / pokračovanie' if index else ''),'Zdrojové ID pri tvrdeniach odkazujú na tento register. Verejné zdroje poskytujú uvedený rozsah dôkazov; modelové zdroje sú interné predpoklady.')
            for source in chunk:
                self.heading('['+source.id+']')
                self.text(source.title)
                if self.rich:self.text(self.data['source_claims'].get(source.id,'Rozsah je uvedený v pôvodných podkladoch.'),'small')
                if source.url:
                    url=str(source.url)
                    self.add(p('<a href="'+escape(url,{'"':'&quot;'})+'" color="#316551">'+escape(url)+'</a>','small',markup=True))
                else:self.text('Interný modelový zdroj; verejný odkaz nie je k dispozícii.','small')
            if index==len(chunks)-1:
                self.heading('Metodika a identita dokumentu')
                self.text('Obsah bol zostavený z konkrétneho výsledku porovnania. Export je deterministický okrem dátumu vydania; nemení vstupy, skóre ani výber projektu. Každý verejný odkaz je klikateľný. Dostupnosť sa pri otvorení môže zmeniť.','small')
                self.text(f'Snímka porovnania: {self.identifier}. Kandidát: {self.candidate.id}. '+('Verejné podklady prezentačného dossier boli kontrolované '+self.data['verified_on']+'.' if self.rich else 'Dátumy a rozsah dôkazov sú prevzaté z poskytnutého kontextu.'),'small')
    def footer(self,c,doc):
        c.saveState();c.setFillColor(INK);c.setFont('DossierBold',9);c.drawString(48,A4[1]-31,'investadvisor.');c.setFont('Dossier',7);c.setFillColor(MUTED)
        c.drawRightString(A4[0]-48,A4[1]-31,'INVESTIČNÝ DOSSIER  /  '+('ULOŽENÉ DEMO' if self.report.mode=='saved_demo' else 'ŽIVÝ VÝSLEDOK'))
        c.setStrokeColor(LINE);c.setLineWidth(.5);c.line(48,43,A4[0]-48,43)
        c.drawString(48,29,self.identifier+'  /  '+('Modelové analýzy, reálne zdroje' if self.rich else 'Podklady pre ďalšiu prípravu'))
        c.drawRightString(A4[0]-48,29,f'{doc.page:02d}');c.restoreState()
    def render(self):
        self.cover();self.decision()
        if self.rich:
            if self.candidate.id=='cottage':self.location_basis()
            self.budget_basis()
        else:self.generic_basis()
        self.analyst('demand')
        if self.rich and self.candidate.id=='cottage':self.history()
        self.analyst('location');self.analyst('economics')
        if self.rich and self.candidate.id=='cottage':self.economics()
        self.analyst('budget')
        if self.rich and self.candidate.id=='cottage':self.budget_stress()
        self.scores();self.judge();self.gaps()
        if self.rich and self.candidate.id=='cottage':self.risks()
        self.comparables();self.sources()
        stream=BytesIO()
        doc=SimpleDocTemplate(stream,pagesize=A4,rightMargin=48,leftMargin=48,topMargin=63,bottomMargin=61,
            title=self.candidate.title+' - InvestAdvisor',author='InvestAdvisor',subject='Uložené demo' if self.report.mode=='saved_demo' else 'Export výsledku',pageCompression=1)
        doc.build(self.story,onFirstPage=self.footer,onLaterPages=self.footer)
        return stream.getvalue()


def render_candidate_pdf(comparison: OpportunityReport, candidate_id: CandidateId) -> bytes:
    candidate=next(c for c in comparison.candidates if c.id==candidate_id)
    return Dossier(comparison,candidate).render()


def pdf_filename(candidate_id: CandidateId) -> str:
    return f'investadvisor-{FILES[candidate_id]}.pdf'
