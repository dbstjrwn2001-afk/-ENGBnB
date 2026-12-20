import random

# topic | prerequisite index | explanation | Korean | example | target | form | roles | POS
DATA = """8품사|0|명사·대명사는 이름과 그 대용어, 동사는 동작이나 상태, 형용사·부사는 꾸밈, 전치사·접속사는 관계와 연결, 감탄사는 감정을 나타내요.|새들이 아름답게 노래한다.|Birds sing beautifully.|beautifully|1|SVM|명동부
문장 성분|1|주어는 누가, 동사는 무엇을 하는지, 목적어는 대상을 알려줘요. 보어는 상태를 보충하고 수식어는 정보를 더해요.|나는 책을 좋아한다.|I like books.|books|3|SVO|대동명
1형식|2|주어와 동사만으로 뜻이 완성돼요.|아기들이 잔다.|Babies sleep.|sleep|1|SV|명동
2형식|3|주어의 상태를 보어로 설명해요.|그녀는 행복하다.|She is happy.|happy|2|SVC|대동형
3형식|3|동사 뒤에 동작의 대상이 와요.|우리는 테니스를 친다.|We play tennis.|tennis|3|SVO|대동명
4형식|5|누구에게 무엇을 주는지 두 목적어를 써요.|그는 나에게 꽃을 준다.|He gives me flowers.|me|4|SVOO|대동대명
5형식|5|목적어 뒤에 그 대상의 상태나 이름을 덧붙여요.|너는 나를 행복하게 한다.|You make me happy.|happy|5|SVOC|대동대형
be동사|4|현재형은 I am, you are, he/she/it is로 맞춰요.|나는 피곤하다.|I am tired.|am|2|SVC|대동형
일반동사|5|현재 시제의 3인칭 단수 주어에는 보통 동사에 s를 붙여요.|그녀는 차를 좋아한다.|She likes tea.|likes|3|SVO|대동명
조동사|9|can 뒤에는 동사원형이 와요.|그는 수영할 수 있다.|He can swim.|swim|1|SVV|대조동
현재|9|습관은 현재형으로 표현해요.|나는 매일 걷는다.|I walk daily.|walk|1|SVM|대동부
과거|11|끝난 일은 과거형으로 써요. go는 went로 변해요.|나는 어제 집에 갔다.|I went home yesterday.|went|1|SVMM|대동부부
미래|10|앞으로 할 일은 will과 동사원형으로 나타낼 수 있어요.|내일 전화할게.|I will call you tomorrow.|call|3|SVVOM|대조동대부
진행|8|지금 하는 동작은 be 뒤에 동사-ing를 써요.|그들은 달리고 있다.|They are running.|running|1|SVV|대동동
완료|12|과거 경험이 현재와 이어질 때 have/has와 과거분사를 써요.|나는 서울에 방문한 적이 있다.|I have visited Seoul.|visited|3|SVVO|대조동명
부정문|9|일반동사는 do/does not 뒤에 원형을 써요.|나는 커피를 마시지 않는다.|I do not drink coffee.|drink|3|SVMVO|대조부동명
의문문|16|일반동사 질문은 Do/Does를 주어 앞으로 보내요.|너는 음악을 좋아하니?|Do you like music?|Do|3|VSVO|조대동명
전치사|2|in은 공간 안에 있음을 나타내요.|나는 서울에 산다.|I live in Seoul.|in|1|SVMM|대동전명
접속사|5|and는 같은 역할의 말을 이어요.|나는 사과와 배를 좋아한다.|I like apples and pears.|and|3|SVOOO|대동명접명
to부정사|5|want 뒤에 to와 동사원형으로 하고 싶은 일을 써요.|나는 여행하고 싶다.|I want to travel.|to|3|SVOO|대동표동
동명사|5|enjoy 뒤에는 동사-ing를 명사처럼 써요.|나는 독서를 즐긴다.|I enjoy reading.|reading|3|SVO|대동동
관계사|19|who는 앞의 사람을 설명하는 절을 이끌어요.|나는 노래하는 소녀를 안다.|I know a girl who sings.|who|3|SVOOMM|대동관명대동"""
L = {}
for line in DATA.splitlines():
    t, p, d, ko, en, a, f, r, pos = line.split("|")
    L[t] = {
        "parent": list(L)[int(p) - 1] if int(p) else "",
        "why": d,
        "ko": ko,
        "en": en,
        "a": a,
        "form": f + "형식",
        "roles": r,
        "pos": pos,
    }
TOP = list(L)


def norm(s):
    return s.strip().rstrip(".?!").lower().split()


def question(t, mode="빈칸"):
    l = L[t]
    en = l["en"]
    prompt = l["ko"]
    answer = en
    if mode == "빈칸":
        prompt += "  /  " + en.replace(l["a"], "____", 1)
        answer = l["a"]
    if mode == "배열":
        words = en.rstrip(".?").split()
        i = random.randrange(1, len(words))
        prompt += "  /  " + " · ".join(words[i:] + words[:i])
    return {
        "topic": t,
        "prompt": prompt,
        "answer": answer,
        "en": en,
        "why": l["why"],
        "mode": mode,
    }


def sample(en):
    for t, l in L.items():
        if norm(en) == norm(l["en"]):
            return {
                "original": en,
                "corrected": l["en"],
                "translation": l["ko"],
                "form": l["form"],
                "tense": t if t in TOP[11:15] else "현재",
                "reason": "예문과 일치",
                "suggestion": "",
                "topic": t,
                "words": [
                    {
                        "word": w,
                        "pos": dict(
                            zip(
                                "명대동형부전접조표관",
                                [
                                    "명사",
                                    "대명사",
                                    "동사",
                                    "형용사",
                                    "부사",
                                    "전치사",
                                    "접속사",
                                    "조동사",
                                    "부정사표지",
                                    "관사",
                                ],
                            )
                        )[p],
                        "role": r,
                    }
                    for w, p, r in zip(en.split(), l["pos"], l["roles"])
                ],
            }
