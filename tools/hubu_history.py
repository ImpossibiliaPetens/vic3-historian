"""大清开局的规模，出自《清史稿》。改数只改这里，再跑 hubu_yamen_gen.py。

衙门：每管十个州县厅一级，不足一级算一级。州县数按地理志各府“领”几州几县，归到游戏的州（看州里有哪些城）。
　　地理志记的是清末；道光以后才设的（归绥、东三省新设的府县，台湾后分的县）已剔去。
河工局：每年约六十万两一级。食货志六：东河、南河岁修三百八十余万两；道光中另案东河一百五十余万、南河二百七十余万，
　　合八百万上下，照另案的比例分给南河、东河（南河九级，东河五级）。北河、海塘不足一级的算一级。荆江、桑园围是民修，不设。
"""
# 州: (州县厅数, 府)
SEATS = {
    "SHANDONG": (105, "山东，除德州"), "HENAN": (107, "河南除归德、陈州，加山西蒲、解、绛"), "SHANXI": (84, "山西除蒲、解、绛、归绥"),
    "ZHILI": (90, "保定 正定 大名 顺德 广平 河间 易 冀 赵 深 定 德州"), "BEIJING": (56, "顺天 天津 承德 永平 遵化 宣化"),
    "SUZHOU": (36, "苏州 松江 太仓 常州 通州 海门"), "NANJING": (20, "江宁 镇江 太平 滁 和"), "JIANGSU": (17, "淮安 扬州 海州"),
    "NORTHERN_ANHUI": (42, "徐州 凤阳 颍州 泗 归德 陈州"), "SOUTHERN_ANHUI": (34, "安庆 庐州 徽州 宁国 池州 六安 广德"),
    "ZHEJIANG": (78, "浙江"), "JIANGXI": (80, "江西"), "FUJIAN": (60, "福建"), "FORMOSA": (7, "台湾府四县三厅"),
    "WESTERN_HUBEI": (35, "荆州 襄阳 郧阳 宜昌 施南 荆门"), "EASTERN_HUBEI": (33, "武昌 汉阳 黄州 安陆 德安"), "HUNAN": (76, "湖南"),
    "SICHUAN": (71, "成都 叙州 宁远 雅州 嘉定 邛 资 茂 眉 泸 永宁"), "CHONGQING": (70, "重庆 保宁 顺庆 夔州 龙安 潼川 绥定 绵 忠 酉阳"),
    "GUANGDONG": (56, "广州 肇庆 罗定 高 雷 廉 琼"), "SHAOZHOU": (35, "韶州 南雄 连 惠州 潮州 嘉应"), "GUANGXI": (76, "广西，不算土司"),
    "GUIZHOU": (62, "贵州，不算土司"), "YUNNAN": (88, "云南，不算土司"), "XIAN": (90, "陕西"),
    "NINGXIA": (46, "兰州 平凉 巩昌 庆阳 宁夏 泾 固原 阶 秦"), "GANSU": (21, "西宁 凉州 甘州 肃 安西"),
    "SHENGJING": (15, "奉天 锦州"), "SOUTHERN_MANCHURIA": (3, "吉林三厅"), "NORTHERN_MANCHURIA": (0, "黑龙江，将军管旗")}
PEOPLE_PER_LEVEL = 2_400_000  # 三亿八千万人、一千六百来个州县；别国照此按人口算
# 州: (级数, 堤况实, 堤况报, 修法, 说明)
RIVERS = {
    "JIANGSU": (6, 30, 45, "reed", "南河淮扬道：清口、高堰、运河，道光四年高堰刚决过"),
    "NORTHERN_ANHUI": (3, 35, 45, "reed", "南河徐州道"),
    "HENAN": (3, 35, 45, "reed", "东河豫省各厅"),
    "SHANDONG": (2, 40, 50, "reed", "东河山东运河、曹河"),
    "BEIJING": (1, 40, 50, "reed", "北河永定河，道光十四年刚决过"),
    "ZHEJIANG": (1, 60, 65, "stone", "海塘，道光十三年起大修，石塘"),
}
# 河工局上限，每二百里堤（渠、塘）一级。州: (里数, 有没有出处, 说明)。
# 有出处的：黄河故道南北筑堤约一千四百六十里，豫鲁段近三百三十里，其余在江苏（李发根）；山东台庄至临清运堤八百里（河渠志二）；
# 直隶官堤民堤三四千里（河渠志四，李鸿章光绪七年奏）；钱塘江口两岸海塘三百多公里；宁夏汉渠一百九十余里、唐渠三百二十余里；桑园围不到四十公里。
# 其余没找到总里数，是照水网大小估的。
DIKES = {
    "JIANGSU": (2600, 1, "黄河两岸、运河两岸、高堰、范公堤"), "NORTHERN_ANHUI": (1400, 1, "黄河徐州、归德段两岸，淮北民堤"),
    "HENAN": (1000, 1, "黄河豫省段两岸、沁河"), "SHANDONG": (1000, 1, "运堤八百里，加曹、单黄河堤"),
    "ZHILI": (2400, 1, "千里长堤、子牙、滹沱、南运河"), "BEIJING": (1000, 1, "永定河、北运河"),
    "ZHEJIANG": (600, 1, "钱塘江口海塘"), "SUZHOU": (1000, 0, "江南海塘、太湖圩"), "NANJING": (600, 0, "江堤、圩田"),
    "SOUTHERN_ANHUI": (800, 0, "无为等处江堤、圩田"), "JIANGXI": (800, 0, "鄱阳湖圩堤"),
    "WESTERN_HUBEI": (1400, 0, "荆州万城堤、江汉堤"), "EASTERN_HUBEI": (1800, 0, "江汉堤、垸堤"), "HUNAN": (1600, 0, "洞庭湖堤垸"),
    "GUANGDONG": (1200, 0, "珠江基围"), "SHAOZHOU": (400, 0, "韩江、东江堤"), "GUANGXI": (200, 0, "灵渠、西江"),
    "FUJIAN": (200, 0, "木兰陂、沿海塘"), "FORMOSA": (200, 0, "八堡圳"), "SICHUAN": (600, 0, "都江堰渠系"), "CHONGQING": (0, 0, "峡谷江岸，无堤"),
    "YUNNAN": (200, 0, "滇池、洱海水利"), "GUIZHOU": (0, 0, "山地"), "SHANXI": (400, 0, "汾河渠"), "XIAN": (400, 0, "泾渭渠、汉中堰"),
    "NINGXIA": (800, 1, "宁夏汉、唐、大清、惠农四渠"), "GANSU": (400, 0, "河西渠"), "SHENGJING": (400, 0, "辽河"),
    "SOUTHERN_MANCHURIA": (200, 0, "松花江"), "NORTHERN_MANCHURIA": (0, 0, "荒地"),
}
# 别国照州的水系特征：三角洲 12，大河 6，低地国家另写；没有大河的看田，每一百五十块一级，最多两级
DELTAS = "bengal_delta cauvery_delta irrwaddy_delta mekong_delta chao_phraya_delta nile_river mississippi_river po_river".split()
RIVER_TRAITS = """rhine_river elbe_river oder_river rhone_river loire_river seine_river danube_river drava_river volga_river dnieper_river don_river
ohio_river st_lawrence_river columbia_river rio_grande_river orinoco_river uruguay_river parana_river paraguay_river amazon_river guadalquivir
douro_river tagus_river congo_river niger_river zambezi_river white_nile tigris_river euphrates_river indus_river ganges_river brahmaputra_river
mekong_river kapuas_river sarawak_river pearl_river yangtze_river yellow_river irtysh_river ob_river angara_river yenisei_river murray_darling_basin""".split()
LOWLANDS = {"HOLLAND": 12, "FRIESLAND": 8, "GELRE": 8, "FLANDERS": 6}


def dike_level(li: int) -> int:
    return li // 200


# 原版 1836 年各州的政府行政机构级数。衙门接过它的差事，一级顶两级，所以开局不得少于它的一半：江宁、苏州、北京本来衙门就多
VANILLA_ADMIN = {"SICHUAN": 8, "YUNNAN": 6, "GUIZHOU": 9, "SHAOZHOU": 6, "GUANGXI": 7, "BEIJING": 16, "SOUTHERN_MANCHURIA": 4, "SHANXI": 6, "NINGXIA": 4,
                 "XIAN": 3, "CHONGQING": 9, "GUANGDONG": 9, "FUJIAN": 8, "ZHEJIANG": 7, "JIANGSU": 9, "NANJING": 13, "HENAN": 12, "ZHILI": 10, "JIANGXI": 8,
                 "SOUTHERN_ANHUI": 8, "NORTHERN_ANHUI": 7, "WESTERN_HUBEI": 6, "EASTERN_HUBEI": 6, "HUNAN": 4, "SHANDONG": 6, "SUZHOU": 12}


def seat_level(n: int, state: str = "") -> int:
    return max(1, (n + 5) // 10, (VANILLA_ADMIN.get(state, 0) + 1) // 2)
