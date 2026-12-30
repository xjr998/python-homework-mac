"""本地解析、分段、归一化和可复算的规则。没有网络请求。"""
import io
import re
import unicodedata
import zipfile
from collections import OrderedDict
from pathlib import Path

SECTION_NAMES = {
    "education": ["教育背景", "教育经历", "教育", "education"],
    "experience": ["工作经历", "实习经历", "工作经验", "实习", "experience"],
    "skills": ["专业技能", "技术技能", "技能", "skills"],
    "projects": ["项目经历", "项目经验", "项目", "projects"],
}
SYNONYMS = {
    "python": ["python", "python3"], "sql": ["sql", "结构化查询语言"],
    "sqlite": ["sqlite", "sqlite3"], "excel": ["excel", "电子表格"],
    "数据分析": ["数据分析", "data analysis"], "机器学习": ["机器学习", "machine learning"],
    "团队协作": ["团队协作", "团队合作", "teamwork"],
    "沟通": ["沟通", "communication"], "git": ["git", "版本控制"],
    "fastapi": ["fastapi"], "pandas": ["pandas"], "numpy": ["numpy"],
    "pytorch": ["pytorch"], "linux": ["linux"], "docker": ["docker"],
    "数据清洗": ["数据清洗", "data cleaning"], "可视化": ["可视化", "visualization"],
    "本科": ["本科", "学士", "bachelor"], "英语": ["英语", "english"],
}
STOPWORDS = {"负责", "岗位", "要求", "能力", "相关", "具备", "熟悉", "优先", "以上", "工作", "使用", "进行", "能够", "任职", "职责", "我们", "以及", "良好", "经验", "掌握", "技术", "至少", "具有", "的", "和", "与", "等", "有", "对", "能", "将", "为", "是", "在", "完成", "参与", "专业", "较强", "实习生", "加分", "招聘", "任职要求", "岗位职责", "实习", "不限"}
EXTREME_TERMS = ["最", "第一", "国家级", "世界级", "顶级", "唯一", "绝对", "百分之百", "100%", "100％", "零风险", "保证录用", "必过", "无敌", "全网", "史无前例"]


def normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()


def canonical(term):
    term = normalize(term).strip()
    for key, values in SYNONYMS.items():
        if term in [normalize(x) for x in values]:
            return key
    return term


def aliases(term):
    return list(dict.fromkeys([term] + SYNONYMS.get(canonical(term), [])))


def keyword_hit(term, text):
    """按题目要求使用真实子串：不会悄悄换成向量相似度或词边界。"""
    text = normalize(text)
    return any(normalize(alias) in text for alias in aliases(term))


def extract_keywords(jd):
    import jieba
    jieba.setLogLevel(40)
    # jieba 默认缓存写系统临时目录；改为项目 runtime 下，避免修改系统 Python。
    cache = Path(__file__).resolve().parent.parent / "runtime" / "python" / "lib" / "python3.12" / "site-packages" / "_jieba_cache"
    cache.mkdir(exist_ok=True)
    jieba.dt.tmp_dir = str(cache)
    found = OrderedDict()
    for key in SYNONYMS:
        if keyword_hit(key, jd):
            found[key] = None
    for token in re.findall(r"[A-Za-z][A-Za-z0-9+#.\-]*", jd):
        term = canonical(token.strip(".-"))
        if len(term) >= 2 and term not in STOPWORDS:
            found[term] = None
    # 只加入实际出现在JD里的中文片段；固定清单+分词均可在报告复算。
    for token in jieba.lcut(jd):
        token = token.strip()
        if 2 <= len(token) <= 10 and re.fullmatch(r"[\u4e00-\u9fff]+", token) and token not in STOPWORDS:
            term = canonical(token)
            if not any(term != key and term in key for key in found):
                found[term] = None
    return list(found)  # 不按匹配结果删词，不人为截断分母。


def parse_document(data, filename):
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader
        if not data.startswith(b"%PDF-"):
            raise ValueError("文件内容不是有效PDF")
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise ValueError("请先解密PDF后再上传")
            if len(reader.pages) > 30:
                raise ValueError("简历最多30页")
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("PDF解析失败，请重新导出PDF或使用DOCX") from exc
        if len(text.strip()) < 20:
            raise ValueError("PDF没有足够可提取文字，可能为扫描件；请上传含文本层的PDF或DOCX，本工具不调用OCR服务")
    elif suffix == ".docx":
        from docx import Document
        from docx.oxml.ns import qn
        from docx.table import Table
        from docx.text.paragraph import Paragraph
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if sum(x.file_size for x in archive.infolist()) > 32 * 1024 * 1024:
                    raise ValueError("DOCX解压后超过32MB限制")
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("不是有效DOCX文档")
            document = Document(io.BytesIO(data))
            lines = []
            # 按正文顺序遍历段落和表格，避免先取段落再取表格导致教育/经历串段。
            for child in document.element.body.iterchildren():
                if child.tag == qn("w:p"):
                    lines.append(Paragraph(child, document).text)
                elif child.tag == qn("w:tbl"):
                    for row in Table(child, document).rows:
                        lines.append(" | ".join(cell.text for cell in row.cells))
            text = "\n".join(lines)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("DOCX解析失败，请检查文档是否损坏") from exc
    else:
        raise ValueError("只支持.pdf和.docx，不支持.doc或改后缀的文件")
    text = text.replace("\x00", "").strip()
    if not text or len(text) > 60000:
        raise ValueError("简历为空或超过60000字符，请精简后重试")
    return text


def split_sections(text):
    sections = {"other": [] , **{key: [] for key in SECTION_NAMES}}
    current = "other"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        heading = line.strip("# :：-—•·").casefold()
        matched = next((key for key, names in SECTION_NAMES.items() if heading in names), None)
        if matched:
            current = matched
        else:
            sections[current].append(line)
    bullets = []
    candidates = sections["experience"] + sections["projects"]
    if not candidates:
        candidates = [line for line in text.splitlines() if re.match(r"\s*[-•·●]", line)]
    for line in candidates:
        line = re.sub(r"^\s*(?:[-•·●]|\d+[.)、])\s*", "", line).strip()
        if len(line) >= 12:
            bullets.append({"id": f"B{len(bullets)+1:03d}", "source": line})
    return sections, bullets


def numbers(text):
    # 中文数字也纳入无出处数字检查，保留单位与百分比。
    pattern = r"\d+(?:\.\d+)?\s*(?:%|％|万|亿|千|百|小时|分钟|秒|毫秒|人|个|条|项|次|天|年|月|分|倍)?|[一二三四五六七八九十百千万亿两]+(?:%|％|万|亿|人|个|条|项|次|天|年|月|倍)"
    return re.findall(pattern, text)


def is_quantified(text):
    # 排除只有日期、版本、序号的 Bullet；必须有数量/指标单位。
    return bool(re.search(r"(?:\d+(?:\.\d+)?|[一二三四五六七八九十百千万两]+)\s*(?:%|％|万条|千条|条|人|个|项|次|小时|分钟|毫秒|秒|倍|天|周)", text))


def extreme_hits(text):
    folded = normalize(text)
    return [term for term in EXTREME_TERMS if normalize(term) in folded]


def sanitize_extremes(text):
    # 去掉“最”等绝对化词；数字型100%不能直接删数字，整段降为待人工核实。
    if any(term in normalize(text) for term in ["100%", "百分之百"]):
        return "【建议补充：原文含绝对化表述，请核实并用客观事实替换】"
    for term in EXTREME_TERMS:
        text = re.sub(re.escape(term), "", text, flags=re.I)
    return text


def star_parts(source):
    clauses = [x.strip(" 。；;") for x in re.split(r"[；;。]|(?<=[，,])(?=为|通过|使用|采用|完成|负责|参与|提升|降低|使|结果)", source) if x.strip(" 。；;")]
    patterns = {
        "S": r"针对|面向|在.+(?:项目|场景|期间)|背景|情境",
        "T": r"目标|任务|需要|旨在|为了解决|为了",
        "A": r"负责|参与|开发|设计|实现|使用|采用|通过|构建|编写|清洗|测试|完成",
        "R": r"提升|降低|减少|达到|实现了|结果|产出|交付|准确率|耗时|覆盖|处理了",
    }
    return {key: "；".join(x for x in clauses if re.search(pattern, x)) for key, pattern in patterns.items()}
