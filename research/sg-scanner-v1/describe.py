"""Brief identification hints. Terms are rule-based and are not verified brands or SKUs."""
import re
from parse_sg import state,read_json,Path,clean

# Aliases for identifying products without reproducing full listing text or images.
KNOWN="""ShieldMonster|LionShield|Spigen|UGREEN|Baseus|Nillkin|ANKER|ESR|Ringke|Belkin|Mcdodo|Vention|Xiaomi|Soundcore|Sony|JBL|QCY|Bose|Sennheiser|Edifier|Jabra|Huawei|AirPods|Redmi|CMF|Creative|Nothing|Marshall|Lenovo|ASUS|Acer|Dell|Aftershock|HP|MSI|MacBook|ABEX|Microsoft|Tefal|Tiger|Philips|Panasonic|Midea|Toshiba|Zojirushi|Mayer|Cornell|PowerPac|Toyomi|CUCKOO|Russell Hobbs|EuropAce|JisuLife|Nitecore|Stryv|Braun|Enchen|Kemei|Gillette|Remington|Wahl|BEYOND|Biodance|Anua|Mediheal|Innisfree|Laneige|Dr.Jart|COSRX|SK-II|Saborino|Torriden|Abib|Dove|Sukin|Dettol|Kirei Kirei|Lifebuoy|Lux|Shokubutsu|Aveeno|Cetaphil|CeraVe|Eucerin|Neutrogena|Nivea|Biore|Johnson|OSIM|OGAWA|Renpho|Theragun|Breo|RedMart|Rascals|BELLO|Huggies|Pigeon|Kodomo|Pureen|Tollyjoy|Watsons|MamyPoko|Merries|Drypers|Pampers|Applecrumby|Bzu Bzu|Moony|Goo.N|Offspring|Kong|ZippyPaws|Nescafe|Nescafé|OldTown|Super Coffee|Gold Kili|Ah Huat|Kopiko|Owl|Essenso|Starbucks|Moccona|Maxim|UCC|Notti|Royal Canin|Bronco|Hill's|Orijen|Acana|Purina|Pedigree|Taste of the Wild|Wellness|Kleenex|Scott|Vinda|Charmin|Beautex|Premier|FairPrice|Tessa|Paseo|Top Super|Persil|Dynamo|Fab|Breeze|Attack|Walch|Bio-Home|Softlan|Downy|Kao|Arm & Hammer|Epinova|Canningvale|Akemi|IKEA|Koala Home|Hinomi|Sihoo|ErgoTune|Secretlab|Musso|Iuiga|ZANZEA|Nike|Adidas|Puma|New Balance|Skechers|Reebok|Converse|ASICS|Onitsuka Tiger|Vans|Under Armour|Fila|Crocs|Warrior|Giordano|Uniqlo|Gildan|Champion|Calvin Klein|Rockbros|Ray-Ban|Oakley|Daniel Wellington|Swarovski|Casio|Seiko|Fossil|Citizen|Guess|Michael Kors|Owala|Dutch Lady|Stanley|Hydro Flask|Tyeso|Thermos|LocknLock|CAMELBAK|Nalgene|Yonex|Victor|Li-Ning|Kawasaki|Wilson|Sonax|Meguiar's|Turtle Wax|Seametal|Karcher|SAMSUNG|LG|KDK|Sharp|Prism+|Dyson"""
CODES=re.compile(r'(?<![\w])(?:'+ '|'.join(map(re.escape,sorted(KNOWN.split('|'),key=len,reverse=True)))+r')(?![\w])',re.I)
SPEC=re.compile(r'(?<![\d.])\d{1,4}(?:\.\d{1,2})?\s?(?:m[lL]|KG|[gGL]|oz|cm|mm|pcs?|rolls?|GB|TB|mAh|pack|ply|inch|sheets?|packs?)(?![a-z])',re.I)
FEATURE=[
('HDMI','HDMI'),('ethernet|lan cable|RJ45','网线'),('usb-? ?c|type.?c','Type-C'),('tempered','钢化'),('privacy','防窥'),('magsafe','磁吸'),('iphone','iPhone'),('ipad','iPad'),('android','安卓'),
('noise cancelling|anc\\b','降噪'),('wireless','无线'),('gaming','游戏'),('refurbished|renewed','翻新'),('induction|\\bih\\b','IH'),('steam','蒸煮'),('smart tv','智能电视'),('neck','颈部'),('turbo','涡轮'),('portable|mini','便携'),('handheld','手持'),('cooling','制冷'),
('shaver','剃须'),('replacement|refill','替换装'),('cleansing|cleaner','清洁'),('hydrating|moistur','保湿'),('ampoule','安瓶'),('collagen','胶原'),('sensitive','敏感肌'),('unscented|fragrance free','无香'),('anti.?bact','抑菌'),('guasha','刮痧'),
('massage gun','按摩枪'),('foot','足部'),('\\bpants\\b','拉拉裤'),('squeak','发声'),('chew','磨牙'),('bone','骨形'),('rope','绳结'),('ball','球形'),('puppy','幼犬'),('chicken','鸡肉'),('salmon','三文鱼'),('decaf','低因'),('3.in.1','三合一'),('white coffee','白咖啡'),('black coffee','黑咖啡'),('low suds','低泡'),('colour|color','护色'),('cotton','棉质'),('disposable','一次性'),('microfiber|microfibre','超细纤维'),
('folding|foldable','折叠'),('ergonomic','人体工学'),('mesh','网布'),('floral','印花'),('denim','牛仔'),('maxi','长款'),('midi','中长款'),('running','跑步'),('school','学生'),('unisex','中性款'),('quick dry|dry.?fit|dri.?fit','速干'),('oversize','宽松'),('polarized','偏光'),('goggles','护目镜'),('digital','电子'),('quartz','石英'),('automatic','机械'),('steel','钢质'),('insulated','保温'),('straw','吸管'),('badminton','羽球'),('grip','握把'),('wax','车蜡'),('brush','刷具'),('hook','挂钩'),('pad','垫片')]
def hint(title,code,name):
    terms=[]
    hit=CODES.search(title)
    if hit:terms.append(hit.group(0))
    if code=='05':
        z=re.search(r'(?i)\b(?:ThinkPad|IdeaPad|Vivobook|Zenbook|Swift|MacBook|LOQ|Aspire|Yoga|Legion|ROG|Predator)\b(?:\s+[A-Za-z]?\d{1,2}[a-zA-Z]?)?',title)
        if z and z.group().lower()not in ' '.join(terms).lower():terms.append(z.group())
    if code=='04':
        z=re.search(r'(?i)\b(?:[A-Z]{1,3}\d{1,4}[a-z]{0,2}(?: NC)?|WF-\w+)\b',title)
        if z:terms.append(z.group())
    if code=='14':
        z=re.search(r'\b(?:3XL|XXXL|XXL|2XL|XL|XS|L|M|S)\b',title)
        if z:terms.append(z.group())
    if code in ('05','06','08','11','13','14','16','17','18','19','20','28'):
        base=re.sub(r'\[[^\]]*(?:free|extra|bonus|gift)[^\]]*\]','',title,flags=re.I)
        z=(re.search(r'(?i)(?<!\d)\d{1,4}(?:\.\d+)?\s?(?:GB|TB|INCH)\b',base) if code=='05' else SPEC.search(base))
        if z:terms.append(z.group())
    features=[]
    allowed={'01':(3,7),'02':(0,3),'03':(5,9),'04':(9,11),'05':(11,13),'06':(13,15),'07':(15,16),'08':(16,21),'09':(21,24),'10':(24,29),'11':(22,30),'12':(30,33),'13':(27,30),'14':(33,34),'15':(34,39),'16':(42,46),'17':(39,42),'18':(48,49),'19':(46,48),'20':(48,51),'21':(51,54),'22':(54,58),'23':(58,61),'24':(60,63),'25':(58,61),'26':(63,65),'27':(65,69),'28':(68,71),'29':(71,73),'30':(73,75),'31':(75,77)}
    for p,label in FEATURE[slice(*allowed.get(code,(0,0)))]:
        if re.search(p,title,re.I) and label not in name:features.append(label)
    return ' · '.join(terms[:2]+features[:1]) or ''
def populate(folders):
    labels={}
    for folder in map(Path,folders):
        for m in read_json(folder/'manifest.json'):
            if m['role']not in ('sample','all_check')or m['state']!='ok':continue
            _,items=state((folder/(m['board']+'.html')).read_text(encoding='utf8'))
            for x in items:
                labels[(m['board'],str(x['itemId']))]=hint(clean(x.get('itemTitle')),m['board'][1:],m['name'])
    return labels
