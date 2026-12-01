"""Explanations of the codes for the code sheet of the review workbook.

Chinese (the "代码" sheet) and English (the "Codes" sheet). The full
definitions are in docs/typology.md. All three cover every code in
``schema.TYPES``, ``schema.FACETS``, ``schema.DEPARTS`` and
``schema.STATUSES``; tests/test_codebook.py checks this.
"""

from __future__ import annotations

# code -> (中文名, 含义, 本案例中的例子)
TYPES_ZH: dict[str, tuple[str, str, str]] = {
    "NONE": ("无异文",
             "下游读法与抄手模型给出的预期读法相同，没有需要解释的差异。",
             "自动编码行的大多数。"),
    "TD": ("声调删除",
           "抄手的规则去掉了声调。这是抄写方案本身造成的损失，无法从下游恢复。",
           "liusinitic-asjp：北京\"红\" x u ŋ ³⁵ 写作 xuN。"),
    "TS": ("变调丢失",
           "只保留本调，去掉了连读变调。",
           "liusinitic-form-to-segments：北京\"这里\" tʂɤ⁵¹⁻⁵³ 在 Segments 中只记 ⁵¹。"),
    "SM": ("音类归并",
           "抄写方案把上游的两个或更多音段写成同一个符号，原有的对立在下游消失。",
           "ASJP 码把 ʂ 和 ɕ 都写作 S；liusinitic 的 Segments 去掉儿化的 r（北京\"根\" kər⁵⁵ 记作 k ə）。"),
    "RE": ("再展开",
           "把粗的记法按配置表展开成细的记法。展开后的音段看起来精确，但不来自原始材料。",
           "asjp-reexpansion：ASJP 码 na 展开为 BIPA 的 n ɐ。"),
    "SG": ("切分",
           "两个读法只在空格或音节边界上不同。",
           "如 iEci 与 iɛ tsɿ。"),
    "NT": ("记法",
           "同一个音换了一种写法，内容没有变。",
           "北京\"黑\" A 作 ei、B 作 3i；liusinitic 把原书调值下的短横写作 *。"),
    "CV": ("抄手习惯",
           "某一位转写者固定使用、但公开的转写方案没有写明的写法。成规律地出现，可以写成规则。",
           "ASJP 转写者把北京的 ɑ 写作 a（qibin-ran.yaml）；liusinitic 的数字化者把桂林原书的 ɤŋ 一律写作 ɤn。"),
    "EN": ("编码",
           "字符编码或 Unicode 规范化造成的差异，或拆字。",
           "如\"竹固\"一类的拆字。本案例暂无。"),
    "IN": ("层间不一致",
           "同一传本的两层（如 liusinitic 的 Form 与 Segments）不对应。",
           "梅县\"鱼\" Form 作 n̩，Segments 作 n n̩。"),
    "LX": ("选词",
           "两个传本为同一概念给出了不同的词。",
           "绩溪\"肚子\"：原书与 A 作 肚子，B 作 vi（可能是\"胃\"）。"),
    "SL": ("同义选择",
           "一方给出几个同义形式，或选了来源所列同义形式中的另一个。",
           "绩溪\"太阳\"：B 给出三个形式，A 只有 太阳。"),
    "MO": ("形态增删",
           "一个读法比另一个多或少一个词缀或语素（子、头、个、见等），词根相同。",
           "北京\"舌头\"：原书与 A 作 舌，B 作 舌头（So th3u）。"),
    "MP": ("错位",
           "下游的读法属于另一个概念，相当于抄错了行。两个概念在下游词表中编号相邻时，标记加 adjacent。",
           "绩溪\"咬\"：B 的 Chie7 是\"吃\"的读法，两项在 ASJP 词表中相邻（55 与 56）。"),
    "OM": ("缺失",
           "上游有这一位置的形式，下游没有。",
           "本案例暂无。"),
    "AD": ("增加",
           "下游有这一位置的形式，上游没有。",
           "预编码 upstream-missing 的默认类型。"),
    "TY": ("录入错误",
           "抄写一个形式时的差错：符号错了、少了或多了。",
           "梅县\"肝\"：原书 kon³³，A 作 lon³³，B 作 kon。"),
    "EM": ("校改",
           "后一传本（或后一层）改动了来源的读法，因为它认为那里有错或前后不一。改得对不对另说：可能改回了原书的读法，也可能改成了原书没有的读法。任何细心的转写者都可能这样改，所以不作谱系证据。",
           "北京\"肚子\"：原书 tu⁵¹ tsʰɿ⁰（\"子\"印作送气，似为原书之误），A 照录，B 作 tu ci；桂林\"风\"：A 的 Form 作 fɤn，Segments 改回原书的 f ɤ ŋ。"),
    "UL": ("上游层间损失",
           "用来对校的上游层自己丢掉了信息，而下游保留了它。差异来自上游，不是下游的异文。",
           "北京\"角\"：liusinitic 的 Segments 去掉儿化的 r，B 作 Ciaur。"),
    "ID": ("语言身份",
           "两个传本把同一份词表归到不同的语言或方言。",
           "桂林：ASJP 作 mand1415（官话），liusinitic 作 guil1241（桂林平话）。"),
    "AT": ("署名",
           "作者或来源的署名不同，或丢失了。",
           "见 metrics/attribution.csv。"),
    "LC": ("许可",
           "许可条款不同。",
           "见 metrics/visibility.csv。"),
    "PV": ("来源声明",
           "对材料来源的说明不同或缺失。",
           "ASJP v19 的 sources.csv 把作者和书名写成问号。"),
}

# facet -> (中文名, 说明, {取值: 含义})
FACETS_ZH: dict[str, tuple[str, str, dict[str, str]]] = {
    "level": ("层级", "差异发生在哪一层。", {
        "form": "形式：读法的写法或语音",
        "meaning": "意义：词或概念",
        "identity": "身份：语言或方言点",
        "paratext": "副文本：署名、许可、来源说明",
    }),
    "greg": ("实质性/偶然性", "沿用 Greg 的区分。", {
        "substantive": "实质性：改变了读法所记的语音或词",
        "accidental": "偶然性：只改写法，不改内容",
    }),
    "cause": ("成因", "差异最可能的来由。", {
        "design": "设计：抄写方案必然造成",
        "habit": "习惯：某一转写者的固定写法",
        "error": "错误：无意的差错",
        "choice": "选择：有意的取舍",
        "unknown": "不明",
    }),
    "reversible": ("可逆性", "能否从下游恢复上游的读法。", {
        "yes": "可逆",
        "no": "不可逆",
        "n.a.": "不适用（如选词）",
        "unknown": "不明",
    }),
    "weight": ("谱系权重", "这类差异能否作为传本关系的证据。", {
        "polygenetic": "多源性：不同的抄手可能各自产生，不作证据",
        "conjunctive": "连接性：两个传本共有时，提示它们有共同来源",
        "separative": "分离性：一方有而另一方没有，说明后者不是抄自前者",
        "unknown": "不明",
    }),
}

DEPARTS_ZH: dict[str, str] = {
    "upstream": "上游偏离原书，下游与原书一致。在用 A 代替原书的边上（如 liusinitic-asjp），这一行是 A 的问题，不算 B 的异文。",
    "downstream": "下游偏离原书，上游与原书一致。",
    "both": "上下游都偏离原书。",
    "": "空：该位置没有核对原书。",
}

PRECODES_ZH: dict[str, str] = {
    "identical": "一致：只用抄写方案就能复现，没有损失。默认类型 NONE，状态 auto。",
    "designed": "设计性损失：只用抄写方案就能复现，但有声调删除或音类归并等损失（见标记）。状态 auto。",
    "habit": "抄手习惯：加上转写者的习惯规则才能复现。默认类型 CV，状态 auto。",
    "misplaced": "错位：下游读法等于同一方言点另一个概念的预期读法。默认类型 MP。",
    "affix": "形态增删：一个读法包含另一个读法的全部词，并多出至少一个词。默认类型 MO。",
    "residual": "其余：不能复现，相似度不低于 0.5。类型留给编码者。",
    "different-word": "选词：不能复现，相似度低于 0.5。默认类型 LX。",
    "layer": "层间不一致：同一传本的两层不能对应。默认类型 IN。",
    "upstream-missing": "上游缺失：只有下游有这一位置。默认类型 AD。",
}

FLAGS_ZH: dict[str, str] = {
    "TD": "去掉了声调",
    "TS": "去掉了连读变调（文本规则的类型）",
    "SM:x>Y(z)": "音段 x 写作 Y，与 z 合并",
    "RE": "按配置表再展开",
    "NT": "记法改写（文本规则的类型）",
    "CV": "用到了转写者的习惯规则",
    "MP:<概念>": "下游读法等于该概念的预期读法；加 :adjacent 表示两项在下游词表中相邻",
    "SG": "去掉空格后相同",
    "SL": "两边读法的个数不同",
}

STATUSES_ZH: dict[str, str] = {
    "auto": "自动编码，只作抽查",
    "pending": "待编码",
    "first-pass": "第一遍编码（DeepSeek-V4-Pro），待复核",
    "revised": "第一遍编码在原书核对后修订（second-pass.yaml），待复核；prior_type 列是修订前的类型",
    "reviewed": "复核者同意",
    "changed": "复核者修改了编码",
    "query": "待讨论",
}

DECISIONS_ZH: dict[str, str] = {
    "accept": "同意现在的编码",
    "change": "修改：在 new_* 列中只填要改的项",
    "query": "待讨论：在 note 中写明疑问",
}


# ----- English, for workbooks exported or translated with lang="en" ----------
# The same content as docs/typology.md, as short table entries.

# code -> (meaning, example from the case)
TYPES_EN: dict[str, tuple[str, str]] = {
    "NONE": ("The downstream reading equals the expected reading; nothing to explain.",
             "Most automatic rows."),
    "TD": ("The scheme drops tone. A designed loss that cannot be undone from the downstream.",
           "liusinitic-asjp: Beijing 红 x u ŋ ³⁵ is written xuN."),
    "TS": ("The citation tone is kept and the sandhi value dropped.",
           "liusinitic-form-to-segments: Beijing 这里 tʂɤ⁵¹⁻⁵³ keeps only ⁵¹ in the Segments."),
    "SM": ("The scheme writes two or more upstream segments with one symbol, so their contrast is lost.",
           "ASJP code writes both ʂ and ɕ as S; liusinitic's Segments drop the r of erhua (Beijing 根 kər⁵⁵ becomes k ə)."),
    "RE": ("A coarse notation is expanded into a finer one by a profile. The segments look precise but do not "
           "come from the source.", "asjp-reexpansion: ASJP na becomes BIPA n ɐ."),
    "SG": ("The readings differ only in spaces or syllable boundaries.", "iEci and iɛ tsɿ."),
    "NT": ("The same sound is written another way; the content does not change.",
           "Beijing 黑: A ei, B 3i; liusinitic writes the book's underline under a tone value as *."),
    "CV": ("A regular way of writing that one transcriber uses and the published scheme does not state. It "
           "recurs, so it can be written as a rule.",
           "The ASJP transcriber writes Beijing ɑ as a (qibin-ran.yaml); liusinitic's digitisation writes the "
           "book's Guilin ɤŋ as ɤn."),
    "EN": ("A difference of character encoding or Unicode normalisation, or a character split into parts.",
           "None in this case."),
    "IN": ("Two layers of one witness do not correspond, and nothing shows which is right.",
           "Meixian 鱼: n̩ in liusinitic's Form, n n̩ in its Segments."),
    "LX": ("The witnesses give different words for the concept.",
           "Jixi BELLY: the book and A have 肚子; B has vi, probably 胃."),
    "SL": ("One witness gives several synonyms, or another of the synonyms its source lists.",
           "Jixi SUN: B gives three forms; A gives 太阳 only."),
    "MO": ("One reading has an affix or morpheme (子, 头, 个, 见) that the other lacks; the root is the same.",
           "Beijing TONGUE: the book and A have 舌; B has 舌头 (So th3u)."),
    "MP": ("The downstream reading belongs to another concept, as if copied from another line. The flag adds "
           "adjacent when the two concepts are neighbours in the downstream list.",
           "Jixi BITE: B's Chie7 is the reading of EAT (items 55 and 56)."),
    "OM": ("The upstream has a form at the locus; the downstream does not.", "None in this case."),
    "AD": ("The downstream has a form at the locus; the upstream does not.",
           "Default type of the pre-code upstream-missing."),
    "TY": ("A slip in copying one form: a wrong, missing or extra symbol.",
           "Meixian 肝: the book prints kon³³, A has lon³³, B has kon."),
    "EM": ("A later witness or layer changes a reading of its source that it takes for an error or an "
           "inconsistency. Right or wrong, the change is the same type. Any careful transcriber may make it, "
           "so it is not evidence of descent.",
           "Beijing 肚子: the book prints an aspirated 子, A copies it, B writes ci; Guilin 风: A's Form has fɤn, "
           "its Segments restore the book's f ɤ ŋ."),
    "UL": ("The upstream layer used for the collation has itself lost information that the downstream keeps. "
           "The difference comes from the upstream.",
           "Beijing HORN: liusinitic's Segments drop the r of erhua; B has Ciaur."),
    "ID": ("The witnesses assign the list to different languages or doculects.",
           "Guilin: ASJP mand1415 (Mandarin), liusinitic guil1241 (Guilin Pinghua)."),
    "AT": ("The authors or the source are credited differently, or not at all.", "See metrics/attribution.csv."),
    "LC": ("The terms of use differ.", "See metrics/visibility.csv."),
    "PV": ("The statement of where the data come from differs or is missing.",
           "ASJP v19's sources.csv writes the book's authors and title as question marks."),
}

# facet -> (what it describes, {value: meaning})
FACETS_EN: dict[str, tuple[str, dict[str, str]]] = {
    "level": ("Where the difference lies.", {
        "form": "the written form or sound",
        "meaning": "the word or concept",
        "identity": "the language or doculect",
        "paratext": "credits, licence, statement of source",
    }),
    "greg": ("Greg's distinction.", {
        "substantive": "the change alters the sound or word recorded",
        "accidental": "only the way of writing changes",
    }),
    "cause": ("The most likely origin of the difference.", {
        "design": "the transcription scheme makes it",
        "habit": "one transcriber's regular way of writing",
        "error": "an unintended slip",
        "choice": "a deliberate decision",
        "unknown": "not known",
    }),
    "reversible": ("Whether the upstream reading can be recovered from the downstream.", {
        "yes": "reversible",
        "no": "irreversible",
        "n.a.": "not applicable (for example a different word)",
        "unknown": "not known",
    }),
    "weight": ("Whether this kind of difference is evidence of how the witnesses are related.", {
        "polygenetic": "scribes may produce it independently; no evidence of descent",
        "conjunctive": "shared by two witnesses, it points to a common source",
        "separative": "present in one witness and absent from another, it shows that the second was not "
                      "copied from the first",
        "unknown": "not known",
    }),
}

DEPARTS_EN: dict[str, str] = {
    "upstream": "The upstream departs from the printed source; the downstream agrees with it. On an edge that "
                "uses A as a stand-in for the source (liusinitic-asjp), such a row records a fault of A, and the stemma does not count it as a variant of B.",
    "downstream": "The downstream departs from the printed source; the upstream agrees with it.",
    "both": "Both readings depart from the printed source.",
    "": "Empty: the locus has not been checked against the printed source.",
}

PRECODES_EN: dict[str, str] = {
    "identical": "The scheme alone reproduces the downstream reading, with no loss. Default type NONE; status auto.",
    "designed": "The scheme alone reproduces it, with losses such as tone deletion or mergers (see the flags). "
                "Status auto.",
    "habit": "The transcriber's conventions are needed to reproduce it. Default type CV; status auto.",
    "misplaced": "The downstream reading equals the expected reading of another concept of the same doculect. "
                 "Default type MP.",
    "affix": "One reading has all the words of the other and at least one more. Default type MO.",
    "residual": "Not reproduced; similarity at least 0.5. The type is left to the coder.",
    "different-word": "Not reproduced; similarity below 0.5. Default type LX.",
    "layer": "Two layers of one witness do not correspond. Default type IN.",
    "upstream-missing": "Only the downstream has the locus. Default type AD.",
}

FLAGS_EN: dict[str, str] = {
    "TD": "tone deleted",
    "TS": "sandhi value dropped (type of a text rule)",
    "SM:x>Y(z)": "segment x written Y, merged with z",
    "RE": "re-expanded by an orthography profile",
    "NT": "a notation rewritten (type of a text rule)",
    "CV": "a convention of the transcriber applied",
    "MP:<concept>": "the reading of that concept; :adjacent if the two are neighbours in the downstream list",
    "SG": "the readings are equal without spaces",
    "SL": "the two sides have different numbers of readings",
}

STATUSES_EN: dict[str, str] = {
    "auto": "coded by the program; reviewed by sampling",
    "pending": "waiting for a first pass",
    "first-pass": "coded by the coder (DeepSeek-V4-Pro) with reasons; waiting for review",
    "revised": "first pass revised after the check against the printed source (second-pass.yaml); waiting for "
               "review; prior_type holds the first-pass type",
    "reviewed": "the reviewer accepted the code",
    "changed": "the reviewer changed the code",
    "query": "to be discussed",
}

DECISIONS_EN: dict[str, str] = {
    "accept": "the reviewer agrees with the code",
    "change": "the reviewer gives only the new values in the new_* columns",
    "query": "the row needs discussion; the question goes in note",
}
