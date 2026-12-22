from builder import Lesson

lesson = L = Lesson("05", "semantic_search", "Embeddings and semantic search", uses=("matplotlib",))

L.md("""
# Notebook 5: Embeddings and semantic search

**Time:** about 3h. **You need:** notebooks 1 to 4 finished. The first run downloads three AI models (about 800 MB).

This is where OptiStore becomes intelligent. You type "how much money can we spend?" and it finds "Le budget du projet est de 50 000 euros": another language, and not one word in common.

**You will be able to explain**
- how a computer turns the meaning of a text into numbers
- what cosine similarity measures, and what it does *not* mean
- how to choose a model with an exam, and not with its reputation
- why we cut documents into chunks, and how the size changes the results
- how a vector index works, and when you need an approximate one
- what embeddings do **not** understand. Few candidates can answer that one

This notebook is the base of almost everything that follows: near duplicates, RAG, the chatbot, the agents.
""")
L.code("""
import os
import re
import time

import matplotlib.pyplot as plt
import numpy as np

from coursekit import (
    add_dependencies, catch_up, check, check_mutants, check_quiz, playground, progress,
    project_dir, run_tests, setup, show_tree, terminal,
)
from coursekit.plots import AQUA, BLUE, ORANGE

setup("05")
""")
L.md("""
**Warm-up, from memory:**
1. When do you write `def` and not `async def` for a route?
2. Why does a scan answer 202 immediately?
3. What is a migration, and why not simply call `create_all()`?
""")
L.fold("Answers", """
1. When it uses libraries that wait in a blocking way, or when it computes. FastAPI then runs it in a thread.
2. The work is accepted but not finished. The client asks for its state later.
3. A versioned change of the tables. `create_all()` creates missing tables but never changes an existing one.
""")

# ------------------------------------------------------------------ 1
L.md("""
---
## 1. The problem: words are not meaning

Here is a small company. 24 documents, in French and in English, like in many real companies. And 23 questions, each with the document that answers it. This list is our **exam**: every method of this notebook will take it.

*To be honest with you:* I wrote the questions on purpose without using the words of the documents. It is a hard exam for a search by words. Keep that in mind when you compare.
""")
CORPUS = '''
documents = {
    "invoice.pdf": "Invoice from the electricity company, to be paid before March 15.",
    "salaries.xlsx": "Table of the monthly wages of all employees.",
    "remote.docx": "Employees may work from home two days per week.",
    "onboarding.pdf": "Welcome! On your first day you will receive a laptop and a badge.",
    "backup.md": "A copy of the database is saved every night in another region.",
    "passwords.md": "Use a password manager and never reuse the same secret twice.",
    "storage.md": "Old files are moved to a cheaper storage class after 90 days.",
    "lease.pdf": "The rent of the office is due on the first day of each month.",
    "warranty.pdf": "A broken product is replaced for free during the first two years.",
    "survey.docx": "Most customers say that delivery takes too long.",
    "logo.docx": "The logo must stay blue and never be stretched.",
    "recipe.txt": "Cook the pasta for nine minutes, then add the tomato sauce.",
    "training.docx": "Every employee can follow one online course per quarter.",
    # and 11 in French
    "budget.txt": "Le budget du projet est de 50 000 euros pour l'année.",
    "expenses.docx": "Les frais de déplacement sont remboursés sur présentation des tickets.",
    "leave.docx": "Chaque salarié a droit à 25 jours de congés payés par an.",
    "interview.docx": "Questions à poser aux candidats pendant l'entretien d'embauche.",
    "outage.md": "Le site était hors ligne pendant deux heures à cause d'un disque plein.",
    "gdpr.pdf": "Les données personnelles des clients sont effacées après trois ans.",
    "contract.pdf": "Le client peut résilier le contrat avec un préavis de 30 jours.",
    "campaign.pptx": "Publicités sur Instagram pour attirer des clients plus jeunes.",
    "newsletter.md": "Abonnez-vous pour recevoir nos nouveautés par e-mail.",
    "party.txt": "Le repas de Noël de l'équipe aura lieu au restaurant italien.",
    "parking.txt": "Les places de stationnement sont réservées aux visiteurs.",
}
questions = {
    "how much money can we spend?": "budget.txt",
    "power bill": "invoice.pdf",
    "who pays for my train ticket?": "expenses.docx",
    "how many days of vacation do I get?": "leave.docx",
    "what happens when a new colleague arrives?": "onboarding.pdf",
    "why was the website down?": "outage.md",
    "how long do we keep private information?": "gdpr.pdf",
    "how can a customer cancel?": "contract.pdf",
    "social media advertising": "campaign.pptx",
    "Christmas dinner": "party.txt",
    "where can guests leave their car?": "parking.txt",
    # and 12 in French
    "combien gagnent les employés ?": "salaries.xlsx",
    "télétravail": "remote.docx",
    "préparer un recrutement": "interview.docx",
    "comment récupérer nos données après une catastrophe ?": "backup.md",
    "conseils de sécurité pour mon compte": "passwords.md",
    "réduire le coût des archives": "storage.md",
    "loyer": "lease.pdf",
    "mon appareil ne marche plus": "warranty.pdf",
    "de quoi se plaignent les acheteurs ?": "survey.docx",
    "règles pour utiliser notre image de marque": "logo.docx",
    "que manger ce soir ?": "recipe.txt",
    "apprendre de nouvelles compétences": "training.docx",
}
'''.strip()
L.code(CORPUS + """

names = list(documents)
texts = list(documents.values())
print(len(documents), "documents,", len(questions), "questions")
""")
L.md("""
First try: count the words in common between the question and each document.
""")
L.code(r"""
def words(text):
    return re.findall(r"\w+", text.lower())

def common_words(question, text):
    return len(set(words(question)) & set(words(text)))

for question in ("rent of the office", "loyer", "how much money can we spend?"):
    scores = [common_words(question, text) for text in texts]
    best = int(np.argmax(scores))
    print(f"{question:<30} -> {names[best]:<14} ({scores[best]} words in common)")
""")
L.md("""
- "rent of the office" works: same words.
- "loyer" finds nothing: the document says *rent*. With 0 everywhere, the "best" is simply the first one.
- "how much money can we spend?" finds the wrong document, thanks to a word like *can* or *we* that means nothing.

Two problems: **synonyms and languages** (same meaning, other words), and **common words** (same words, no meaning). Let's solve the second one first. It is easier, and it introduces the central idea: *a text becomes a list of numbers*.
""")

# ------------------------------------------------------------------ 2
L.md("""
---
## 2. A text becomes a vector

**Definition.** A **vector** is a list of numbers. You can see it as a point, or as an arrow from zero to this point.

**Bag of words.** Take all the words of all the documents: this is the **vocabulary**. A text becomes a list with one number per word of the vocabulary: how many times it contains this word. The order of the words is lost, as if you had shaken them in a bag.
""")
L.code("""
tiny = ["the cat sleeps", "the dog sleeps", "the invoice is paid"]
vocabulary = sorted({word for text in tiny for word in words(text)})
bag = np.array([[words(text).count(word) for word in vocabulary] for text in tiny])

print(vocabulary)
for text, row in zip(tiny, bag):
    print(row, text)
""")
L.md("""
### Comparing two vectors: the cosine

How close are two texts? We look at the **angle** between their arrows.

- Same direction: cosine = **1**
- Nothing in common (a right angle): cosine = **0**
- Opposite directions: cosine = **-1**

$$\\cos(a, b) = \\frac{a \\cdot b}{\\lVert a \\rVert \\; \\lVert b \\rVert}$$

In words: multiply the numbers two by two and add everything (the **dot product**, `a @ b` in NumPy), then divide by the two lengths (`np.linalg.norm`).

**Why the angle, and not the distance?** Because of the length of the texts. "budget" and "budget budget budget" talk about the same thing. Their points are far from each other, but their direction is the same.

### Exercise 2.1

Write `cosine`. If one of the vectors contains only zeros, return `0.0` (you can't divide by zero).
""")
L.exercise("""
def cosine(a, b):
    lengths = ____
    if lengths == 0:
        return 0.0
    return ____
""", """
def cosine(a, b):
    lengths = np.linalg.norm(a) * np.linalg.norm(b)
    if lengths == 0:
        return 0.0
    return float(a @ b / lengths)
""")
L.hints("`lengths` is the product of the two norms: `np.linalg.norm(a) * np.linalg.norm(b)`.", "The result is `a @ b / lengths`.")
L.check("2.1", "cosine similarity", """
a, b = np.array([1.0, 2.0, 0.0]), np.array([0.0, 0.0, 3.0])
assert abs(cosine(a, a) - 1) < 1e-9, "a vector and itself: 1"
assert abs(cosine(a, 5 * a) - 1) < 1e-9, "the length must not matter"
assert abs(cosine(a, b)) < 1e-9, "nothing in common: 0"
assert abs(cosine(a, -a) + 1) < 1e-9, "opposite: -1"
assert cosine(a, np.zeros(3)) == 0.0
assert abs(cosine(np.array([1, 0]), np.array([1, 1])) - 0.7071) < 1e-3
""")
L.code("""
print(f"cat / dog     : {cosine(bag[0], bag[1]):.2f}")
print(f"cat / invoice : {cosine(bag[0], bag[2]):.2f}   <- only because of the word 'the'")
""")
L.md("""
**A trick used everywhere in this project.** If all the vectors already have a length of 1, the division disappears: cosine = dot product. So we **normalise** the vectors once when we create them, and then each comparison is only a dot product. That is very fast.

### TF-IDF: rare words matter more

"The" is in every text, so it says nothing. "Invoice" is in one text, so it says a lot. We multiply each count by a weight, the **IDF** (*inverse document frequency*):

$$idf(word) = \\log\\frac{\\text{number of texts}}{\\text{number of texts with this word}}$$

**Predict:** what is the IDF of a word that is in *all* the texts?

### Exercise 2.2

Write `idf`. Use `np.log`. Every word of the vocabulary is in at least one text, so there is no division by zero.
""")
L.exercise("""
def idf(word, texts):
    texts_with_word = ____
    return ____
""", """
def idf(word, texts):
    texts_with_word = sum(word in words(text) for text in texts)
    return np.log(len(texts) / texts_with_word)
""")
L.hints("Count with a sum of true and false: `sum(word in words(text) for text in texts)`.", "Careful: `\"cat\" in \"the category\"` is true. Use `words(text)`, which gives whole words.")
L.check("2.2", "inverse document frequency", """
sample = ["the cat", "the dog", "the category", "the bird"]
assert idf("the", sample) == 0, "a word in every text is worth nothing"
assert abs(idf("cat", sample) - np.log(4)) < 1e-9, "count whole words: 'category' does not contain the word 'cat'"
assert idf("cat", ["cat", "cat cat"]) == 0, "count the texts, not the occurrences"
""")
L.code("""
vocabulary = sorted({word for text in texts for word in words(text)})
weights = np.array([idf(word, texts) for word in vocabulary])

def tfidf(text):
    counts = np.array([words(text).count(word) for word in vocabulary])
    return counts * weights

tfidf_documents = [tfidf(text) for text in texts]

def tfidf_scores(question):
    return np.array([cosine(tfidf(question), document) for document in tfidf_documents])

print("vector length:", len(vocabulary), "- one number per word")
for question in ("rent of the office", "loyer", "how much money can we spend?"):
    scores = tfidf_scores(question)
    print(f"{question:<30} -> {names[int(scores.argmax())]:<14} {scores.max():.2f}")
""")
L.md("""
The common words are under control. But *loyer* and *rent* are still two different columns, as far apart as *loyer* and *pasta*. No amount of counting will ever connect them.

**Do not throw TF-IDF away.** It is instant, it needs no model, and it is unbeatable for exact things: a name, a product code, "invoice 2024-0173". Its modern version, **BM25**, is inside most search engines. In a later notebook we will combine both: words **and** meaning.
""")

# ------------------------------------------------------------------ 3
L.md("""
---
## 3. Where does meaning come from?

How could a program know that a dog looks like a cat, if nobody explains it? In 1957 the linguist J. R. Firth gave an idea that still guides language AI today:

> *You shall know a word by the company it keeps.*

Try it: "I poured some **zorbl** in my cup, added sugar, and it was too hot to drink." You have never seen *zorbl*, but you know what it is. The neighbours told you.

So here is an idea: describe a word not by itself, but by **the words around it**. Let's try with 16 tiny sentences.

**Predict:** *dog* and *cat* never appear in the same sentence. Will their vectors be similar?
""")
L.code("""
animal_sentences = ["the {} sleeps in the garden", "the {} eats its food", "my {} is hungry again", "the vet looks at the {}"]
vehicle_sentences = ["the {} needs more petrol", "the {} drives on the road", "my {} is at the garage", "the mechanic looks at the {}"]
sentences = [s.format(w) for s in animal_sentences for w in ("dog", "cat")]
sentences += [s.format(w) for s in vehicle_sentences for w in ("car", "truck")]

def neighbour_vectors(sentences, window=2):
    vocabulary = sorted({word for sentence in sentences for word in sentence.split()})
    vectors = {word: np.zeros(len(vocabulary)) for word in vocabulary}
    for sentence in sentences:
        tokens = sentence.split()
        for position, word in enumerate(tokens):
            around = tokens[max(0, position - window):position] + tokens[position + 1:position + 1 + window]
            for neighbour in around:
                vectors[word][vocabulary.index(neighbour)] += 1
    return vectors

vectors = neighbour_vectors(sentences)
print("dog and cat in the same sentence:", any("dog" in s and "cat" in s for s in sentences))
for a, b in (("dog", "cat"), ("car", "truck"), ("dog", "car")):
    print(f"{a:>4} / {b:<6} {cosine(vectors[a], vectors[b]):.2f}")
""")
L.md("""
Dog and cat are identical, and the program has never seen them together. **Meaning appeared from the neighbours alone.** (Exactly 1.00 because my sentences are artificial. And dog / car is still quite high because of words like *the* and *my*: you know the fix, it's IDF.)

**From this toy to today**

| Year | Idea | What was new |
|---|---|---|
| 2013 | **word2vec** | A small neural network learns to predict the neighbours. Each word gets a short vector (about 300 numbers) |
| 2017 | **Transformer** | *Attention*: each word looks at all the others. "Bank" gets a different vector near *river* and near *money* |
| 2019 | **Sentence embeddings** (SBERT) | One good vector for a whole sentence |

**Definition.** An **embedding** is a vector learned by a model, where *similar meaning = close vectors*. The numbers one by one mean nothing to us. Only the distances matter.

**How does a model learn to put sentences in the right place?** With **contrastive learning**:
1. Collect millions of pairs that go together: a question and its answer, a sentence and its translation.
2. Take a group of pairs. For each question, the right answer is its own partner. All the other answers of the group are wrong ones.
3. Change the network a little, to **pull** the partners together and **push** the others away. Repeat millions of times.

Translations in the training pairs are the reason why *rent* and *loyer* will be neighbours. You will train a model yourself later in the course.
""")

# ------------------------------------------------------------------ 4
L.md("""
---
## 4. A real embedding model

**sentence-transformers** is the standard library for this. We load a small multilingual model from IBM (I explain this choice in section 5). It downloads once from Hugging Face, the "GitHub of AI models", then works offline. *A warning about `HF_TOKEN` is normal: you don't need an account.*
""")
L.code("""
add_dependencies("numpy>=2.0", "faiss-cpu>=1.9", "sentence-transformers>=6.0", "torch>=2.5")
""")
L.md("""
**A detail that saves gigabytes.** `torch` (PyTorch) is the engine that runs neural networks. On Linux, the normal version brings all the libraries for NVIDIA graphics cards. We measured our environment: **6.3 GB** with them, **1.4 GB** without. Your computer may not be on Linux, but your CI is, and later your Docker image. So we tell uv where to find the light version. Nothing changes on Windows and Mac.
""")
L.code("""
LIGHT_TORCH = '''
# On Linux, the normal torch brings several GB for graphics cards. We only need the CPU version.
[tool.uv.sources]
torch = [{ index = "pytorch-cpu", marker = "sys_platform == 'linux'" }]

[[tool.uv.index]]
name = "pytorch-cpu"
url = "https://download.pytorch.org/whl/cpu"
explicit = true
'''

pyproject = project_dir() / "pyproject.toml"
if "pytorch-cpu" not in pyproject.read_text(encoding="utf-8"):
    with pyproject.open("a", encoding="utf-8", newline="\\n") as stream:
        stream.write(LIGHT_TORCH)
content = pyproject.read_text(encoding="utf-8")
print(content[content.index("# On Linux"):])
""")
L.code("""
from sentence_transformers import SentenceTransformer

GRANITE = "ibm-granite/granite-embedding-107m-multilingual"
model = SentenceTransformer(GRANITE, device="cpu", model_kwargs={"dtype": "float32"})

vector = model.encode("Le loyer du bureau", normalize_embeddings=True)
print("type      :", type(vector).__name__, vector.dtype)
print("shape     :", vector.shape)
print("length    :", round(float(np.linalg.norm(vector)), 3))
print("beginning :", vector[:5].round(3))
print("parameters:", f"{sum(p.numel() for p in model.parameters()):,}")
""")
L.md("""
Any text, short or long, becomes **384 numbers**. 107 million **parameters**: the numbers inside the network, learned during training.

**What about our impossible questions?**
""")
L.code("""
document_vectors = model.encode(texts, normalize_embeddings=True)

for question in ("loyer", "how much money can we spend?", "télétravail", "Christmas dinner"):
    scores = document_vectors @ model.encode(question, normalize_embeddings=True)
    best = int(scores.argmax())
    print(f"{question:<30} -> {scores[best]:.2f}  {texts[best]}")
""")
L.md("""
Take a second to enjoy that one. *Loyer* found a sentence with *rent*.

### Seeing the space

384 dimensions can't be drawn. **PCA** (*principal component analysis*) finds the two directions where the points are the most spread out, and projects everything on them, like the shadow of an object on a wall. Much is lost, but the big groups survive.

Colour = subject, shape = language. **Predict:** will the points group by subject or by language?
""")
L.code("""
subjects = {
    "money": (["The invoice is paid", "The rent went up", "Our salaries are low", "The annual budget"],
              ["La facture est payée", "Le loyer a augmenté", "Nos salaires sont bas", "Le budget annuel"]),
    "computers": (["The server crashed", "Install the update", "The password is wrong", "Save the database"],
                  ["Le serveur est tombé en panne", "Installez la mise à jour", "Le mot de passe est faux", "Sauvegardez la base de données"]),
    "food": (["Cook the pasta", "A slice of cake", "The soup is cold", "Fresh vegetables"],
             ["Faites cuire les pâtes", "Une part de gâteau", "La soupe est froide", "Des légumes frais"]),
}
sentences = [s for english, french in subjects.values() for s in english + french]
points = model.encode(sentences, normalize_embeddings=True)

centred = points - points.mean(axis=0)
_, _, directions = np.linalg.svd(centred, full_matrices=False)        # this is PCA
flat = (centred @ directions[:2].T).reshape(3, 2, 4, 2)               # subject, language, sentence, x/y

figure, axes = plt.subplots(figsize=(7, 4.6))
for subject, colour, group in zip(subjects, (BLUE, ORANGE, AQUA), flat):
    for marker, language, block in zip("o^", ("English", "French"), group):
        axes.scatter(*block.T, color=colour, marker=marker, s=70, edgecolor="white", label=f"{subject}, {language}")
    for english, french in zip(*group):
        axes.plot(*zip(english, french), color=colour, linewidth=1, alpha=0.4, zorder=0)
axes.set(title="24 sentences, each one linked to its translation", xticks=[], yticks=[])
axes.legend(loc="center left", bbox_to_anchor=(1, 0.5))
plt.show()
""")
L.md("""
The subjects form groups, and each sentence stays near its translation. **The model organised the space by meaning, not by language.**

### Tokens: what the model really reads

A model doesn't read letters or words. It reads **tokens**: pieces of words from a fixed list. Frequent words are one token, rare words are cut.
""")
L.code("""
for text in ("The server crashed.", "stockage", "déduplication", "anticonstitutionnellement"):
    print(f"{text:<28}", model.tokenizer.tokenize(text))
print("maximum length:", model.max_seq_length, "tokens")
""")
L.md("""
(The `▁` sign marks the start of a word.) A rough rule: 1 token is about 4 letters in English, a bit less in French. You will use tokens again with LLMs, where they decide the price and the limits.

**The silent trap.** This model reads 512 tokens at most. What happens with a longer text? **Predict:** an error, a slow answer, or something worse?
""")
L.code("""
filler = "The office opens at nine and closes at six. Visitors must sign the register. Coffee is free on Fridays. "
secret = "The code of the safe is 4271."

without_secret = model.encode(filler * 30, normalize_embeddings=True)
with_secret = model.encode(filler * 30 + secret, normalize_embeddings=True)
print("tokens in the text:", len(model.tokenizer.tokenize(filler * 30 + secret)))
print("identical vectors :", np.allclose(without_secret, with_secret, atol=1e-5))
""")
L.md("""
**No error. The end of the text was thrown away in silence.** (The message above comes from my own counting of the tokens. `encode` itself said nothing.) The document would be in your search engine, and nobody could ever find what is on its last pages. Problems like this are why AI engineers check instead of hoping. We will solve it in section 6, by cutting documents into chunks.
""")

# ------------------------------------------------------------------ 5
L.md("""
---
## 5. Choosing a model: give it an exam

There are thousands of models. The professional method: write questions whose answers you know, test each model, count. In AI this is called an **evaluation**, or *eval*, and it is probably the most useful habit of this whole course.

For each question, the engine gives an ordered list. We look at the **rank** of the right document: 1 is perfect.

| Measure | Question it answers | Calculation |
|---|---|---|
| **recall@k** | How often is the right document in the first *k*? | Share of the questions with rank ≤ k |
| **MRR** (*mean reciprocal rank*) | How high is it on average? | Mean of 1/rank: 1 if first, 0.5 if second, 0.33 if third... |

**Why two?** recall@3 doesn't care if the answer is first or third. MRR does. For a chatbot that reads the first 5 results, recall@5 is what matters. For a person who only clicks on the first one, MRR says more.

### Exercise 5.1

`ranks` is a NumPy array like `[1, 3, 1, 12]`.
""")
L.exercise("""
def recall_at(k, ranks):
    return ____

def mrr(ranks):
    return ____
""", """
def recall_at(k, ranks):
    return float(np.mean(ranks <= k))

def mrr(ranks):
    return float(np.mean(1 / ranks))
""")
L.hints("With NumPy, `ranks <= k` gives an array of true and false, and the mean of true and false is a proportion.")
L.check("5.1", "recall@k and MRR", """
ranks = np.array([1, 3, 1, 12])
assert recall_at(1, ranks) == 0.5
assert recall_at(3, ranks) == 0.75
assert recall_at(12, ranks) == 1.0
assert abs(mrr(ranks) - (1 + 1/3 + 1 + 1/12) / 4) < 1e-9
""")
L.md("""
### The candidates

| Model | Known for |
|---|---|
| `all-MiniLM-L6-v2` | One of the most downloaded models in the world, in thousands of tutorials. Trained for English |
| `multilingual-e5-small` | A famous multilingual family. It wants the word `query: ` before questions and `passage: ` before documents, as in its training |
| `granite-embedding-107m-multilingual` | IBM, 12 languages, much less famous |

**Write down your guess** before running the cell. Mine was the second one.
""")
L.code("""
expected = [names.index(name) for name in questions.values()]

def ranks_from(scores):
    '''scores: one row per question, one column per document. Gives the rank of the right document.'''
    right = scores[np.arange(len(expected)), expected]
    return 1 + (scores > right[:, None]).sum(axis=1)

def exam(encoder, query_prefix="", passage_prefix=""):
    passages = encoder.encode([passage_prefix + text for text in texts], normalize_embeddings=True)
    asked = encoder.encode([query_prefix + question for question in questions], normalize_embeddings=True)
    return asked @ passages.T

e5 = SentenceTransformer("intfloat/multilingual-e5-small", device="cpu")
minilm = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
results = {
    "all-MiniLM-L6": exam(minilm),
    "e5-small": exam(e5, "query: ", "passage: "),
    "granite-107m": exam(model),
}

print(f"{'':<15} first  top 3   MRR    scores from ... to")
for name, scores in results.items():
    ranks = ranks_from(scores)
    print(f"{name:<15} {recall_at(1, ranks):4.0%}  {recall_at(3, ranks):5.0%}  {mrr(ranks):.2f}   {scores.min():5.2f} ... {scores.max():.2f}")
""")
L.md("""
(TF-IDF would get 0%: I wrote the questions with no useful word in common.)

The famous E5 is far behind. Before saying "E5 is bad", let's find out **why**. Look at what it puts in its first three places:
""")
L.code("""
document_is_french = np.arange(len(documents)) >= 13            # the 13 English documents come first
question_is_french = np.arange(len(questions)) >= 11             # and the 11 English questions too

for name, scores in results.items():
    top3 = np.argsort(-scores, axis=1)[:, :3]
    same = np.mean([document_is_french[row] == french for row, french in zip(top3, question_is_french)])
    print(f"{name:<15} {same:.0%} of its first results are in the language of the question")
""")
L.md("""
With no preference it would be about 50%. E5 prefers documents written **in the language of the question**, even when they talk about something else. MiniLM has the same problem, for a simpler reason: it barely understands French. Granite looks at the meaning.

### Is 23 questions enough to decide?

**No.** One question is worth 4%, so a difference of 5% means nothing. And I wrote this exam myself. So before choosing the model of your project, I ran a serious one: 360 public texts (Belebele, by Meta), grouped into 90 documents, half French and half English, cut exactly as OptiStore does it. Here is what I measured. You can run it again with `python extras/compare_models.py`.

| Right document in first place | Question in the **same** language | Question in the **other** language |
|---|---|---|
| all-MiniLM-L6-v2 | 77% | 23% |
| paraphrase-multilingual-MiniLM-L12-v2 | 75% | 72% |
| multilingual-e5-small | **91%** | 42% |
| **granite-107m-multilingual (our choice)** | 82% | **79%** |

**So E5 is not a bad model.** In a company with a single language, it wins. With mixed documents, like yours, it misses more than half of the questions asked in the other language.

**Why Granite for OptiStore**
- balanced in both languages
- reads 512 tokens
- small: 214 MB to download, and fast on a normal laptop
- Apache 2.0 licence: free, even in a commercial product. **Always check the licence of a model**

**What it costs us:** 9 points in the same-language case. A bigger model would do better in both columns, and would be slower. There is no best model, there is a best model *for your data and your constraints*. This paragraph is an excellent interview answer, because it has numbers and an honest drawback.

### A local model, or an API?

| | Local model (our choice) | API (Amazon Bedrock, Azure OpenAI, Cohere...) |
|---|---|---|
| Your documents | Never leave the computer | Are sent to a provider |
| Cost | Your electricity | A price per token |
| Quality | Good | Often better |
| Without internet | Works | Doesn't |
| To set up | Heavy libraries, some memory | An HTTP call and a key |

### Read the scores with care

Look again at the "from ... to" column. For E5, a score of 0.70 is among the *worst*. For MiniLM it would be excellent. **A cosine is not a percentage of similarity.** It is only good for sorting the results *of one model*. Never copy a threshold like "0.8 = similar" from a tutorial.
""")

L.md("""
### What embeddings do not understand

**Predict** the order of these pairs, from the most similar to the least similar *for the model*:
""")
L.code("""
pairs = [
    ("The contract is signed.", "Le contrat est signé."),
    ("The contract is signed.", "I like apple pie."),
    ("The cat eats the mouse.", "The mouse eats the cat."),
    ("Le contrat est signé.", "Le contrat n'est pas signé."),
    ("The price is rising.", "The price is falling."),
    ("Budget 2023", "Budget 2024"),
]
scored = [(float(np.prod(model.encode(list(pair), normalize_embeddings=True), axis=0).sum()), pair) for pair in pairs]
for score, (a, b) in sorted(scored, reverse=True):
    print(f"{score:.2f}  {a:<26} | {b}")
""")
L.md("""
A translation (same meaning) and a cat eaten by a mouse (opposite meaning!) get almost the same score. Signed and *not* signed: very similar. Embeddings capture the **subject** of a text very well. Negations, numbers and "who does what to whom" much less.

**The consequence:** embeddings are excellent to *find candidates*, and dangerous to *decide*. Imagine deleting "Budget 2023" because it is "94% similar" to "Budget 2024". This is precisely the problem of notebook 6.
""")

# ------------------------------------------------------------------ 6 chunking
L.md("""
---
## 6. Chunking: cut before you embed

First reason to cut: the model stops reading after 512 tokens. But there is a second one. One vector has to represent everything the text says. **Predict:** the same secret sentence, inside a longer and longer text. What happens to its similarity with the question?
""")
L.code("""
question = model.encode("What is the code of the safe?", normalize_embeddings=True)
repeats = [0, 1, 2, 4, 8, 16]
lengths = [len(filler * n + secret) for n in repeats]
similarities = [float(question @ model.encode(filler * n + secret, normalize_embeddings=True)) for n in repeats]
nothing = float(question @ model.encode(filler, normalize_embeddings=True))

figure, axes = plt.subplots(figsize=(7, 3.2))
axes.plot(lengths, similarities, marker="o")
axes.axhline(nothing, color="gray", linestyle="--", linewidth=1)
axes.annotate("a text that does not contain the answer", (lengths[-1], nothing), xytext=(0, -14),
              textcoords="offset points", ha="right", color="gray")
axes.set(title="The longer the text, the weaker its answer", xlabel="characters in the text",
         ylabel="similarity with the question", ylim=(0.55, 0.95))
plt.show()
""")
L.md("""
The answer is in every one of these texts. But its voice gets lost in the crowd: this is **dilution**. At 1,700 characters, the text with the answer is almost at the level of a text without it.

So we cut documents into **chunks**, and give each chunk its own vector.

**What size?** I measured it with the same public exam:

| Chunk size | Chunks | Same language | Other language |
|---|---|---|---|
| 300 characters | 988 | 84% | 81% |
| **500 (our choice)** | 587 | 82% | 79% |
| 700 | 417 | 80% | 75% |
| 1000 | 284 | 75% | 71% |

Small chunks are more precise. But they give more vectors to store, and later the LLM will receive smaller pieces, with less context to understand them. **500 is our compromise.** The difference with 300 is small, and it costs 40% fewer vectors.

**Where to cut?** In the middle of a word is a bad place. We look for the best break in the second half of the chunk: a paragraph, otherwise a line, otherwise a sentence, otherwise a word.

**Why an overlap?** If an idea is cut exactly in two, neither half contains it. So each chunk repeats the last 100 characters of the previous one.

| Strategy | Idea | When |
|---|---|---|
| Fixed size | Every N characters | Quick test |
| **Recursive** (ours, and LangChain's `RecursiveCharacterTextSplitter`) | The biggest natural break that fits | A very good default |
| By structure | One chunk per section or per page | Clean Markdown, laws, manuals |
| Semantic | Cut where the subject changes, with embeddings | Slower, not always better: measure! |

### Exercise 6.1

`text.rfind(mark, a, b)` gives the position of the **last** `mark` between `a` and `b`, or -1. `find` gives the first one. *(If a cell never stops, there is an endless loop: press the ■ button.)*
""")
L.project("src/optistore/search/__init__.py")
L.project("src/optistore/search/chunking.py", blanks=[
    ("            chunks.append(Chunk(text[start:end], start))", "            ____  # keep this piece, with its position"),
    ('        space = text.find(" ", end - overlap, end)', "        space = ____  # the first space in the last `overlap` characters of the chunk"),
    ("        position = text.rfind(mark, middle, limit)", "        position = ____  # the last `mark` between middle and limit"),
])
L.check("6.1", "chunking", """
story = "\\n\\n".join(f"Paragraph {n}. " + "The cost of storage grows every month. " * 4 for n in range(20))
chunks = chunk_text(story)
assert len(chunks) > 5
position = 0
for chunk in chunks:
    assert len(chunk.text) <= 500
    assert story[chunk.start:chunk.start + len(chunk.text)] == chunk.text, "start must be the position in the document"
    assert chunk.start <= position, "some text was skipped"
    position = chunk.start + len(chunk.text)
assert position == len(story), "the end of the document is missing"
assert all(chunk.text.endswith("\\n\\n") for chunk in chunks[:-1]), "a paragraph is the best place to cut"
assert chunks[1].start < len(chunks[0].text), "no overlap"
assert story[chunks[1].start - 1] == " ", "the second chunk must start at the beginning of a word"
assert chunk_text("  \\n ") == [] and len(chunk_text("short")) == 1
assert len(chunk_text("x" * 2000)) >= 4, "a text without any space must be cut too"
""")

# ------------------------------------------------------------------ 7 index
L.md("""
---
## 7. Finding the nearest vectors, fast

With 24 documents, we compare the question with all of them. That is **brute force**, or *exact search*. With millions, we need something smarter. Or do we? Let's measure before believing.

**The smart way: HNSW** (*hierarchical navigable small world*). Imagine you look for a street in an unknown city, and you can only ask people on the way. You ask someone, they send you to a friend who lives closer, who sends you to another one... Each vector is linked to some neighbours, and we walk from friend to friend, always closer. On top, a few "highways" let you cross the city quickly.

It is very fast, but you may miss the best one, because no path went there. This is an **approximate** search (*ANN, approximate nearest neighbours*). Its quality is measured by the recall@10: *of the 10 real nearest neighbours, how many did it find?*

### Exercise 7.1
""")
L.exercise("""
def recall_of_index(exact, approximate):
    '''Both are lists of lists of ids, one list per question. Return the average share that was found.'''
    ____
""", """
def recall_of_index(exact, approximate):
    '''Both are lists of lists of ids, one list per question. Return the average share that was found.'''
    return float(np.mean([len(set(a) & set(b)) / len(a) for a, b in zip(exact, approximate)]))
""")
L.hints("For one question: the size of the intersection of the two sets, divided by the number of exact neighbours. Then the mean over the questions.")
L.check("7.1", "recall of an approximate index", """
assert recall_of_index([[1, 2], [3, 4]], [[2, 1], [3, 9]]) == 0.75
assert recall_of_index([[1, 2, 3, 4]], [[5, 6, 7, 8]]) == 0.0
""")
L.md("""
**FAISS**, by Meta, is the reference library for this. We test with 50,000 artificial vectors (random, in groups, which looks a little like real data).
""")
L.code("""
import faiss

faiss.omp_set_num_threads(1)                        # one processor core for everybody: a fair comparison
rng = np.random.default_rng(0)
centres = rng.normal(size=(200, 384))

def fake_vectors(count):
    vectors = centres[rng.integers(200, size=count)] + 0.9 * rng.normal(size=(count, 384))
    return (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).astype(np.float32)

many, asked = fake_vectors(50_000), fake_vectors(100)

def timed(search):
    found, times = [], []
    for row in asked:
        started = time.perf_counter()
        found.append(search(row[None]))
        times.append(time.perf_counter() - started)
    return found, np.median(times) * 1000

flat = faiss.IndexFlatIP(384)                       # Flat = no trick, IP = inner product (dot product)
flat.add(many)
exact, milliseconds = timed(lambda q: flat.search(q, 10)[1][0])
print(f"exact search            : {milliseconds:6.2f} ms   recall 100%")

started = time.perf_counter()
hnsw = faiss.IndexHNSWFlat(384, 16, faiss.METRIC_INNER_PRODUCT)
hnsw.add(many)
print(f"(HNSW takes {time.perf_counter() - started:.1f} s to build, a flat index takes nothing)")
for effort in (16, 64, 256):
    hnsw.hnsw.efSearch = effort
    found, milliseconds = timed(lambda q: hnsw.search(q, 10)[1][0])
    print(f"HNSW, effort {effort:<4}       : {milliseconds:6.2f} ms   recall {recall_of_index(exact, found):.0%}")
""")
L.md("""
HNSW is much faster, with a dial (`efSearch`) between speed and quality. But look at the first line. **Exact search in 50,000 chunks takes a few milliseconds.** Nobody can notice that.

**Our choice: exact search.** No missed results, no setting to tune, nothing to rebuild. 50,000 chunks is a few thousand documents. We will change when we *measure* that it is too slow, and thanks to our `VectorIndex` class that will be one line. Choosing the simple solution **and knowing its limit** is what interviewers call seniority.

### And the vector databases?

| | What it is | Choose it when |
|---|---|---|
| **FAISS** (our choice) | A library, in memory | One server, and the vectors are already saved elsewhere |
| **pgvector** | An extension of PostgreSQL | You already have PostgreSQL. A very good default in a company |
| **Chroma** | A simple database for prototypes | Demos, first RAG projects |
| **Qdrant, Weaviate, Milvus** | Servers made for vectors | Many millions of vectors, complex filters |
| **OpenSearch, Azure AI Search** | Managed search engines: words + vectors | You are on AWS or Azure |

### Exercise 7.2: the index of the project

FAISS numbers its vectors 0, 1, 2... We want the ids of our chunks in the database: this is what `IndexIDMap2` adds.
""")
L.project("src/optistore/search/index.py", blanks=[
    ("        k = min(k, len(self))\n", "        k = ____  # never ask for more vectors than there are\n"),
    ("        scores, ids = self._index.search(query, k)\n", "        scores, ids = ____\n"),
])
L.check("7.2", "VectorIndex", """
index = VectorIndex(3)
assert index.search(np.ones((1, 3), dtype=np.float32), 5) == [], "an empty index gives an empty list"
index.add([70, 80, 90], np.array([[1, 0, 0], [0, 1, 0], [0.8, 0.6, 0]], dtype=np.float32))
found = index.search(np.array([[1, 0, 0]], dtype=np.float32), 2)
assert [id_ for id_, _ in found] == [70, 90], found
assert abs(found[1][1] - 0.8) < 1e-6
assert len(index.search(np.array([[1, 0, 0]], dtype=np.float32), 50)) == 3, "FAISS fills the holes with -1: limit k"
""")

# ------------------------------------------------------------------ 8 project
L.md("""
---
## 8. Semantic search in OptiStore

![Indexing and searching](../assets/05_search.svg)

### The embedder

We use an abstract class again, like for the storage. Two versions:
- `SentenceTransformerEmbedder`, the real one.
- `HashingEmbedder`, which only counts words. It knows no meaning, but it starts instantly and needs no download. **Tests must be fast and always give the same result**, so they use this one. We test *our code*, not IBM's model.

**The hashing trick.** A bag of words needs the complete vocabulary in advance. Instead, we compute a hash of each word, and take the remainder of a division by 256: that gives its column. Sometimes two words share a column, and we accept it.
""")
L.project("src/optistore/search/embeddings.py", blanks=[
    ("    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)\n", "    lengths = ____  # the length of each row, with keepdims=True\n"),
    ("                vectors[row, zlib.crc32(word.encode()) % self.dimension] += 1\n", "                ____  # add 1 in the column: crc32 of the word, modulo the dimension\n"),
    ("        return self._encode([self._passage_prefix + text for text in texts])\n", "        return self._encode(____)  # each text, with its prefix in front\n"),
])
L.md("""
| Detail | Why |
|---|---|
| Two methods, `embed_passages` and `embed_query` | Some models treat them differently (E5's prefixes). With one method, someone would forget |
| `name` | We save it with each vector. **Vectors of two different models can never be compared**: they are two different maps |
| `crc32` and not `hash()` | Python changes `hash()` at each start, for security. The saved vectors would be useless tomorrow |
| Import inside `__init__` | `sentence_transformers` takes seconds to load. The command `optistore stats` doesn't need it |
| `np.maximum(lengths, 1e-12)` | Avoids a division by zero for an empty text |
""")
L.hints(
    "`np.linalg.norm(vectors, axis=1, keepdims=True)` gives one length per row, as a column, so the division works row by row.",
    "`vectors[row, zlib.crc32(word.encode()) % self.dimension] += 1`",
)
L.check("8.1", "the embedders", """
import zlib

embedder = HashingEmbedder()
vectors = embedder.embed_passages(["cloud storage", "storage cloud", "pasta", ""])
assert vectors.dtype == np.float32 and vectors.shape == (4, 256)
assert np.allclose(np.linalg.norm(vectors, axis=1), [1, 1, 1, 0]), "each row must have a length of 1"
assert np.allclose(vectors[0], vectors[1]), "the order of the words does not matter"
assert vectors[0, zlib.crc32(b"cloud") % 256] > 0

class Recorder:
    def encode(self, texts, **_):
        self.texts = texts
        return np.ones((len(texts), 2))

fake = SentenceTransformerEmbedder.__new__(SentenceTransformerEmbedder)
fake._model, fake._passage_prefix, fake._query_prefix, fake.dimension = Recorder(), "passage: ", "query: ", 2
fake.embed_passages(["a", "b"])
assert fake._model.texts == ["passage: a", "passage: b"], fake._model.texts
""")
L.md("""
### Saving the vectors

Embedding is the slow part, so we do it once and save the result. A new table, `text_chunks`.
""")
L.project("src/optistore/db/models.py", start="class TextChunk", part=3, blanks=[
    ('    file_id: Mapped[int] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), index=True)\n',
     "    file_id: Mapped[int] = mapped_column(____)  # points to files.id, with CASCADE, and an index\n"),
])
L.check("8.2", "the new table", """
column = TextChunk.__table__.c.file_id
assert column.index, "we often ask for the chunks of one file: add an index"
(key,) = column.foreign_keys
assert key.target_fullname == "files.id" and key.ondelete == "CASCADE", "look at File.location_id, it is the same idea"
""")
L.md("""
| Column | Why |
|---|---|
| `vector` | The 384 numbers as raw bytes: 384 × 4 = 1,536 bytes. Written as text, it would take several times more |
| `model` | To find and replace old vectors when we change the model |
| `file_modified_at` | The date of the file when we read it. If the file changes, the dates differ, so the chunk is out of date |
| `sqlite_autoincrement` | SQLite may give the id of a deleted row to a new one. The index in memory could then point to the wrong chunk |

You changed the models, so you need... a migration! Your turn to remember the routine. The database starts at version 0001, exactly like the one of a user.
""")
L.code("""
database = playground("-search") / "search.db"
os.environ["OPTISTORE_DATABASE_URL"] = f"sqlite:///{database.as_posix()}"

terminal("alembic upgrade 0001")
if not list((project_dir() / "migrations" / "versions").glob("0002*")):
    terminal("alembic revision --autogenerate --rev-id 0002 -m text_chunks")
    terminal("ruff format migrations")
terminal("alembic upgrade head");
""")
L.files.append("migrations/versions/0002_text_chunks.py")
L.code('run_tests("tests/test_migrations.py")')
L.md("""
### Exercise 8.3: the search service

**The most important idea of this file: the database is the source of truth, the index is only a copy.** The index lives in memory and disappears when the program stops. We can always rebuild it from the database in an instant. So there is never a doubt about who is right.

Read the class calmly, then complete it:

- `index_new_files`: finds the files whose text is new or changed, cuts, embeds, saves.
- `refresh`: builds a new index from the database, then replaces the old one in one step. A person searching at that moment sees the old index or the new one, never a half-empty one.
- `search`: asks for 5 times more chunks than files, because several chunks may belong to the same file. Then it keeps the best chunk of each file.
""")
L.project("src/optistore/search/service.py", blanks=[
    ("            vectors = self.embedder.embed_passages([chunk.text for chunk in chunks])\n", "            vectors = ____  # one vector per chunk\n"),
    ("            session.execute(delete(TextChunk).where(TextChunk.file_id == file.id))\n", "            session.execute(____)  # remove the old chunks of this file\n"),
    ("            .where(File.is_present, TextChunk.model == self.embedder.name)\n", "            .where(File.is_present, ____)  # only the vectors made by our model\n"),
    ("            if chunk is None or chunk.file_id in hits:\n", "            if chunk is None or ____:\n"),
])
L.md("""
**`_waiting_files`** contains a new SQL word, `EXISTS`: "keep the files for which there is **no** up-to-date chunk". `~` means *not*. So the same query finds new files, changed files, and *all* the files when the model changes. One rule, three cases.
""")
L.fold("If a text is all spaces, it has no chunk. Is it embedded again at each scan?", """
Yes: with no chunk, `EXISTS` is always false, so the file is always "waiting". In practice `extract.py` already marks these texts as empty and saves nothing in `text`, so they are never selected. Good question to ask yourself when you read a query: *what about the empty case?*
""")
L.md("""
### Exercise 8.4: the tests

Write the three empty ones. `scan(session, location, search)` runs a complete scan and indexes the texts. `LONG_TEXT` is long enough to produce many chunks.
""")
L.project("src/optistore/services.py", replace=True)
L.project("tests/test_search.py", bodies={
    "test_each_file_appears_once": "Write LONG_TEXT in a new file of the folder, long.txt. Scan, search \"storage cost month\": the file must appear exactly once.",
    "test_missing_files_leave_the_results": "Scan. Delete plan.md from the disk. Scan again. Searching \"plan cold files\" must not return it.",
    "test_vectors_of_another_model_are_ignored": """
Scan with the normal search service. Create another one, SearchService(HashingEmbedder(dimension=64)), and refresh it.
It must find nothing, and it must say that 3 files are waiting (the 4th, the broken PDF, has no text).
""",
})
L.hints("Look at the tests around: they use the same three steps. `[hit.file.key for hit in search.search(session, \"...\")]` gives the names of the files found.")
L.mutants("8.3", "tests/test_search.py", "src/optistore/search/service.py", {
    "one result per chunk instead of one per file": ("hits[file.id] = SearchHit", "hits[chunk.id] = SearchHit"),
    "deleted files are still found": (".where(File.is_present, TextChunk.model == self.embedder.name)", ".where(TextChunk.model == self.embedder.name)"),
    "vectors of two models are mixed": (".where(File.is_present, TextChunk.model == self.embedder.name)", ".where(File.is_present)"),
    "the old text of a changed file stays": ("            session.execute(delete(TextChunk).where(TextChunk.file_id == file.id))\n", ""),
    "every file is embedded again at each scan": ("File.text.is_not(None), ~up_to_date)", "File.text.is_not(None))"),
    "a weak passage replaces the best one": ("if chunk is None or chunk.file_id in hits:", "if chunk is None:"),
})
L.md("""
### The route

Four files of notebook 4 need a small change. These cells **replace** them with their new version. Find the difference in each one:
- `deps.py`: a new dependency, `SearchDep`.
- `scans.py`: the background job also receives the search service, to index the new texts.
- `main.py`: loads the model at start-up, not at the first question. The first user must not wait.
- `schemas.py`: two new shapes, added at the end.
""")
L.project("src/optistore/api/deps.py", replace=True)
L.project("src/optistore/api/schemas.py", start="class SearchHitOut", part=2)
L.project("src/optistore/api/routes/scans.py", replace=True)
L.md("""
### Exercise 8.5

Write the arguments of the route: `q` is a text of 2 to 500 characters, `limit` is a number between 1 and 50, 10 by default. You did the same thing in `files.py`.
""")
L.project("src/optistore/api/routes/search.py", blanks=[
    ("    q: Annotated[str, Query(min_length=2, max_length=500)],\n    limit: Annotated[int, Query(ge=1, le=50)] = 10,\n", "    q: ____,\n    limit: ____ = 10,\n"),
])
L.md("""
**Why limit the length of `q`?** The computation time grows with the text. Without a limit, one person could send enormous questions and keep your server busy. And `files_waiting` tells the truth to the user: "3 files are not searchable yet" is better than a silent hole in the results.
""")
L.project("src/optistore/api/main.py", replace=True)
L.project("tests/test_api.py", start="def test_search", part=2)
L.tests("8.5", "tests")

# ------------------------------------------------------------------ 9 real
L.md("""
---
## 9. The real thing

The tests used a fake embedder. Now the complete chain, with the real model: files on the disk → scan → text → chunks → vectors → API.
""")
L.code("""
from fastapi.testclient import TestClient
from optistore.api.main import create_app
from optistore.config import Settings

folder = playground("-company")
for name, text in documents.items():
    (folder / name).with_suffix(".txt").write_text(text, encoding="utf-8")

settings = Settings(_env_file=None, api_key="demo", allowed_roots=[folder], database_url=os.environ["OPTISTORE_DATABASE_URL"])
print("model:", settings.embedding_model)

with TestClient(create_app(settings), headers={"X-API-Key": "demo"}) as client:
    location = client.post("/locations", json={"name": "company", "uri": str(folder)}).json()
    client.post(f"/locations/{location['id']}/scans")
    times = []
    for question in ("how much money can we spend?", "loyer", "why was the website down?", "règles pour utiliser notre image de marque"):
        started = time.perf_counter()
        answer = client.get("/search", params={"q": question, "limit": 2}).json()
        times.append((time.perf_counter() - started) * 1000)
        print()
        print(question)
        for hit in answer["hits"]:
            print(f"   {hit['score']:.2f}  {hit['file']['key']:<16} {hit['passage']}")
print(f"\\nmedian time: {np.median(times):.0f} ms per question, files waiting: {answer['files_waiting']}")
""")
L.md("""
**You built a multilingual semantic search engine.** Not a demo that calls an API: you know what happens at every step, and why.

Notice that the second result is often unrelated, with a score that looks high. The engine always returns something, even when nothing fits. "How do I know that there is *no* answer?" is a real question, and we will come back to it with RAG.

*Try it on your own documents:* change `folder` to a real folder of yours. Reading only, nothing is modified, nothing leaves your computer.
""")
L.code("""
del os.environ["OPTISTORE_DATABASE_URL"]
terminal("ruff check .")
show_tree(project_dir() / "src" / "optistore" / "search")
""")

# ------------------------------------------------------------------ 10 transfer
L.md("""
---
## 10. Transfer challenge: does this offer match my profile?

An alternance offer has requirements. Your CV has lines. Which requirements does your CV cover, and which one should you learn next?

Write `match_offer(requirements, profile, embedder)`. For each requirement, find the line of the profile that is the most similar. Return a list of tuples `(requirement, best line, score)`, **the weakest score first**: these are your gaps.

- `embedder` is one of our `Embedder` classes. A requirement plays the role of a question, a line of the CV the role of a passage.
- `score` is a normal Python `float`.
- An empty profile raises `ValueError`.
""")
L.exercise("""
def match_offer(requirements, profile, embedder):
    # Your code here.
    raise NotImplementedError
""", """
def match_offer(requirements, profile, embedder):
    if not profile:
        raise ValueError("the profile is empty")
    lines = embedder.embed_passages(profile)
    matches = []
    for requirement in requirements:
        scores = lines @ embedder.embed_query(requirement)[0]
        best = int(scores.argmax())
        matches.append((requirement, profile[best], float(scores[best])))
    return sorted(matches, key=lambda match: match[2])
""")
L.check("10.1", "matching an offer and a profile", """
lines = ["python api with fastapi", "sql database design", "team project"]
matches = match_offer(["sql database", "cooking", "python api"], lines, HashingEmbedder())
assert [m[0] for m in matches] == ["cooking", "sql database", "python api"] or [m[0] for m in matches] == ["cooking", "python api", "sql database"], matches
found = {requirement: line for requirement, line, _ in matches}
assert found["sql database"] == "sql database design" and found["python api"] == "python api with fastapi"
assert all(type(score) is float for *_, score in matches)
assert match_offer([], lines, HashingEmbedder()) == []
try:
    match_offer(["python"], [], HashingEmbedder())
except ValueError:
    pass
else:
    raise AssertionError("an empty profile must raise ValueError")
""")
L.md("""
Now with the real model. **Replace these lines with your own CV and a real offer.** Read the result critically: where is it right, and where is it wrong?
""")
L.code("""
profile = [
    "Built a REST API with FastAPI and Pydantic",
    "Designed a relational database with SQLAlchemy and Alembic",
    "Tests automatisés avec pytest, lancés par GitHub Actions",
    "Moteur de recherche sémantique avec FAISS",
    "Travail en équipe sur un projet étudiant de six mois",
]
offer = [
    "Développer des services web en Python",
    "Good knowledge of SQL",
    "Continuous integration",
    "Esprit d'équipe",
    "Deploy containers with Kubernetes",
    "Vendre des contrats d'assurance par téléphone",
]
for requirement, line, score in match_offer(offer, profile, SentenceTransformerEmbedder()):
    print(f"{score:.2f}  {requirement:<46} {line}")
""")
L.fold("What I see in the result with my example", """
**Right:** web services, SQL and team spirit find the correct line, two of them across languages. Selling insurance gets the lowest score.

**Wrong:** "Continuous integration" is almost as low, with an unrelated line, although "Tests automatisés... GitHub Actions" covers it. The CV never *says* "continuous integration", and the model doesn't make the connection. Kubernetes gets a higher score than it, although nothing in the profile covers it.

**Two lessons.** Embeddings suggest, they don't decide. And for your real CV: some recruiters use tools that work like this, so **write the exact words of the offer** when you truly have the skill: "Intégration continue (CI) avec GitHub Actions".
""")

# ------------------------------------------------------------------ 11 quiz
L.md("""
---
## 11. Quiz
""")
L.quiz([
    {"q": "What does a cosine similarity of 0.8 mean?",
     "options": {"A": "The texts are 80% identical", "B": "It depends on the model: it is only useful to compare results of the same model", "C": "The answer is correct with 80% probability"},
     "answer": "B", "why": "Each model has its own range. For one of them, unrelated texts already had 0.7.",
     "wrong": {"A": "Look at the ranges in the table of section 5.", "C": "A similarity is not a probability."}},
    {"q": "You change the embedding model. What must you do with the saved vectors?",
     "options": {"A": "Nothing, vectors are vectors", "B": "Compute all of them again", "C": "Only normalise them again"},
     "answer": "B", "why": "Two models are two different maps. The same position means something else.",
     "wrong": {"A": "Even with the same dimension, the numbers mean different things.", "C": "Normalising changes the length, not the map."}},
    {"q": "Why cut documents into chunks? Two reasons.",
     "options": {"A": "To save disk space, and to hide private data", "B": "The model has a maximum length, and a long text dilutes its details", "C": "Because FAISS only accepts short texts"},
     "answer": "B", "why": "You saw both: the end was ignored in silence, and the similarity went down with the length.",
     "wrong": {"A": "Chunks take *more* space, because of the overlap and the vectors.", "C": "FAISS never sees the text, only numbers."}},
    {"q": "Which pair will an embedding model wrongly find very similar?",
     "options": {"A": "\"The contract is signed\" / \"The contract is not signed\"", "B": "\"The contract is signed\" / \"I like apple pie\"", "C": "\"Budget 2024\" / \"The dog sleeps\""},
     "answer": "A", "why": "Same subject, opposite meaning. Negations and numbers change the vector very little.",
     "wrong": {"B": "Different subjects are well separated.", "C": "Different subjects are well separated."}},
    {"q": "You have 30,000 chunks. Which index?",
     "options": {"A": "Exact search: a few milliseconds and no missed result", "B": "HNSW, because professionals use it", "C": "A cluster of vector databases"},
     "answer": "A", "why": "Measure first. The simple solution is enough, and it is exact.",
     "wrong": {"B": "It adds settings and missed results, to save milliseconds nobody notices.", "C": "A lot of work and money for no benefit at this size."}},
    {"q": "Model A is right on 14 questions out of 23, model B on 15. What do you conclude?",
     "options": {"A": "B is better", "B": "Nothing yet: the test is too small, I need more questions", "C": "Both are bad"},
     "answer": "B", "why": "One question of difference can be luck.",
     "wrong": {"A": "Change one question and the order may change.", "C": "It depends on how hard the questions are."}},
    {"q": "Why does the test suite use `HashingEmbedder` and not the real model?",
     "options": {"A": "It gives better results", "B": "It is instant, needs no download, and always gives the same result", "C": "The real model can't be used in Python tests"},
     "answer": "B", "why": "The tests check our code. The quality of the model is checked by an evaluation.",
     "wrong": {"A": "It knows nothing about meaning.", "C": "It can, but every run would be slow and need a big download."}},
    {"q": "A user searches \"invoice 2024-0173\". What works best?",
     "options": {"A": "Search by words", "B": "Search by meaning", "C": "They are the same"},
     "answer": "A", "why": "An exact code has no meaning. Good engines combine both, and we will do it later.",
     "wrong": {"B": "For the model, all the invoice numbers look alike.", "C": "They fail on opposite kinds of questions."}},
])

L.md("""
---
## 12. Interview questions
""")
L.fold("What is an embedding?", """
A list of numbers that represents a text, made by a neural network so that texts with a similar meaning get close vectors. The network learned from millions of pairs that belong together, pulling them closer and pushing the others away. I compare two embeddings with the cosine similarity. In my project, a French word finds an English document that has no word in common with it.
""")
L.fold("How did you choose your embedding model?", """
With an evaluation. My documents mix French and English, so I tested four small models on 360 public texts in both languages, with my own chunking. The famous E5-small won when the question and the document were in the same language, 91% against 82%, but fell to 42% in the other language, because it prefers documents in the language of the question. IBM's Granite had 79% there. For mixed documents I chose Granite. With a single language I would have chosen E5.
""")
L.fold("How do you choose the size of the chunks?", """
By measuring as well. Small chunks are more precise, because one vector represents one idea. Large chunks give more context. In my tests, going from 1000 to 500 characters raised the first-place score from 75% to 82%, and 300 gave only two more points with many more vectors. So I use 500 with an overlap of 100, and I cut at paragraphs or sentences when possible.
""")
L.fold("Why FAISS and not a vector database?", """
The vectors are already saved in my SQL database, which is the source of truth. FAISS is only an index in memory that I can rebuild at any time. On 50,000 vectors, an exact search takes a few milliseconds. With several servers I would use pgvector with PostgreSQL, and a dedicated engine like Qdrant for many millions of vectors.
""")
L.fold("What are the limits of semantic search?", """
It captures the subject but not the details: a negation, a number or the direction of an action barely change the vector. It is bad for exact codes, where a word search is better. It always returns something, even without a good answer. And its scores can't be read as percentages. So I use it to find candidates, and another step decides.
""")

L.md("""
---
## 13. Keep this page

**The recipe**
1. Extract the text, cut it into chunks (natural breaks, with an overlap)
2. Embed, normalise, save with the **name of the model**
3. Embed the question with **the same model**, take the nearest vectors
4. Group by document, show the best passage
5. Measure with questions whose answers you know

**Vocabulary**

| English | French | In one line |
|---|---|---|
| embedding | plongement, embedding | Vector learned by a model, close = similar |
| cosine similarity | similarité cosinus | The angle between two vectors |
| token | jeton, token | A piece of a word, the unit a model reads |
| chunk | fragment, passage | A piece of a document |
| overlap | chevauchement | What two neighbouring chunks share |
| recall@k | rappel@k | How often the right answer is in the first k |
| nearest neighbour | plus proche voisin | The closest vector |
| vector index | index vectoriel | Structure to find neighbours quickly |
| benchmark | banc d'essai | A shared exam to compare models |

### Now, in your terminal
```bash
cd my_project
git switch main && git pull && git switch -c semantic-search
uv sync && uv run pytest
uv run alembic upgrade head
uv run uvicorn optistore.api.main:create_app --factory --reload
```
Open `/docs`, scan a folder with real documents, and search in both languages. Then commit, push, and open the pull request.

### To go further
- sentence-transformers: https://sbert.net
- The MTEB leaderboard, the big exam of embedding models: https://huggingface.co/spaces/mteb/leaderboard
- FAISS wiki, "Guidelines to choose an index": https://github.com/facebookresearch/faiss/wiki
- The Illustrated Word2vec, by Jay Alammar: https://jalammar.github.io/illustrated-word2vec/
""")
L.code("""
progress()
""")
L.md("""
**Next: notebook 6, near duplicates.** "contract_v2.docx" and "contract_v2_final.docx": the same document? Embeddings will tell you that they are very similar. But they say the same about "Budget 2023" and "Budget 2024". You will build a detector that knows the difference, and prove it with an evaluation.
""")
