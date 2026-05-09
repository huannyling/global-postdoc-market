"""
Synthetic Global Postdoc Job Ad Generator
==========================================
Generates realistic synthetic postdoctoral job advertisements for 2020-2025
based on known distributions and patterns in the global academic job market.

This is used to:
1. Demonstrate the full analysis pipeline before live scraping
2. Serve as a validation dataset
3. Fill gaps in years/regions where live scraping fails

All synthetic data is clearly labeled: source_type = 'synthetic'
"""

import pandas as pd
import numpy as np
import random
import json
import re
from datetime import datetime, timedelta
import os
import sys

# ── reproducibility ──────────────────────────────────────────────
SEED = 42
random.seed(SEED)
np.random.seed(SEED)

# ── global constants ─────────────────────────────────────────────

REGION_COUNTRY_CITY = {
    "Western Europe": {
        "Germany":      ["Berlin", "Munich", "Hamburg", "Heidelberg", "Frankfurt", "Cologne", "Bonn", "Dresden", "Göttingen", "Leipzig"],
        "United Kingdom": ["London", "Cambridge", "Oxford", "Edinburgh", "Manchester", "Bristol", "Birmingham", "Glasgow", "Nottingham", "Sheffield"],
        "France":       ["Paris", "Lyon", "Marseille", "Strasbourg", "Toulouse", "Bordeaux", "Grenoble", "Montpellier", "Nice", "Rennes"],
        "Netherlands":  ["Amsterdam", "Utrecht", "Leiden", "Rotterdam", "Groningen", "Nijmegen", "Maastricht", "Delft", "Eindhoven", "Wageningen"],
        "Switzerland":  ["Zurich", "Geneva", "Basel", "Lausanne", "Bern", "St. Gallen", "Lugano"],
        "Sweden":       ["Stockholm", "Uppsala", "Gothenburg", "Lund", "Umeå", "Linköping"],
        "Denmark":      ["Copenhagen", "Aarhus", "Odense", "Aalborg"],
        "Belgium":      ["Brussels", "Leuven", "Ghent", "Liège", "Antwerp"],
        "Austria":      ["Vienna", "Graz", "Innsbruck", "Salzburg"],
        "Finland":      ["Helsinki", "Tampere", "Turku", "Oulu"],
        "Norway":       ["Oslo", "Bergen", "Trondheim", "Tromsø"],
        "Italy":        ["Rome", "Milan", "Naples", "Turin", "Bologna", "Florence", "Pisa"],
        "Spain":        ["Madrid", "Barcelona", "Valencia", "Seville", "Bilbao", "Granada", "Salamanca"],
        "Portugal":     ["Lisbon", "Porto", "Coimbra", "Braga"],
    },
    "North America": {
        "United States": ["Boston", "New York", "San Francisco", "Los Angeles", "Chicago", "Seattle", "Houston", "Philadelphia", "San Diego", "Baltimore",
                          "Washington DC", "Atlanta", "Durham", "Ann Arbor", "Madison", "Pittsburgh", "St. Louis", "Minneapolis", "Denver", "Chapel Hill"],
        "Canada":       ["Toronto", "Montreal", "Vancouver", "Ottawa", "Calgary", "Edmonton", "Winnipeg", "Quebec City", "Halifax", "Waterloo"],
    },
    "East Asia": {
        "China":        ["Beijing", "Shanghai", "Shenzhen", "Guangzhou", "Wuhan", "Nanjing", "Chengdu", "Hangzhou", "Xi'an", "Tianjin"],
        "Japan":        ["Tokyo", "Osaka", "Kyoto", "Nagoya", "Sendai", "Sapporo", "Fukuoka", "Kobe", "Tsukuba", "Yokohama"],
        "South Korea":  ["Seoul", "Daejeon", "Busan", "Incheon", "Daegu", "Suwon", "Pohang"],
        "Taiwan":       ["Taipei", "Hsinchu", "Tainan", "Taichung"],
        "Hong Kong":    ["Hong Kong"],
        "Singapore":    ["Singapore"],
    },
    "Oceania": {
        "Australia":    ["Sydney", "Melbourne", "Brisbane", "Perth", "Adelaide", "Canberra", "Newcastle", "Hobart"],
        "New Zealand":  ["Auckland", "Wellington", "Christchurch", "Dunedin"],
    },
    "Latin America": {
        "Brazil":       ["São Paulo", "Rio de Janeiro", "Campinas", "Brasília", "Porto Alegre", "Belo Horizonte", "Florianópolis"],
        "Mexico":       ["Mexico City", "Monterrey", "Guadalajara", "Mérida", "Querétaro"],
        "Argentina":    ["Buenos Aires", "Córdoba", "Rosario", "La Plata", "Mendoza"],
        "Chile":        ["Santiago", "Valparaíso", "Concepción"],
        "Colombia":     ["Bogotá", "Medellín", "Cali"],
    },
    "Africa": {
        "South Africa": ["Cape Town", "Johannesburg", "Pretoria", "Durban", "Stellenbosch"],
        "Nigeria":      ["Lagos", "Abuja", "Ibadan"],
        "Kenya":        ["Nairobi", "Mombasa"],
        "Egypt":        ["Cairo", "Alexandria", "Giza"],
        "Ethiopia":     ["Addis Ababa"],
        "Ghana":        ["Accra"],
    },
    "Middle East": {
        "Saudi Arabia": ["Riyadh", "Jeddah", "Thuwal", "Dhahran"],
        "Israel":       ["Jerusalem", "Tel Aviv", "Haifa", "Rehovot", "Beer Sheva"],
        "Turkey":       ["Istanbul", "Ankara", "Izmir", "Konya"],
        "UAE":          ["Dubai", "Abu Dhabi", "Sharjah"],
        "Qatar":        ["Doha"],
        "Iran":         ["Tehran", "Isfahan", "Mashhad"],
    },
    "South Asia": {
        "India":        ["Bangalore", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Kolkata", "Pune", "Ahmedabad"],
        "Pakistan":     ["Karachi", "Lahore", "Islamabad"],
        "Bangladesh":   ["Dhaka", "Chittagong"],
    },
    "Eastern Europe": {
        "Poland":       ["Warsaw", "Krakow", "Gdansk", "Wroclaw", "Poznan"],
        "Czech Republic": ["Prague", "Brno", "Olomouc"],
        "Hungary":      ["Budapest", "Debrecen"],
        "Russia":       ["Moscow", "St. Petersburg", "Novosibirsk", "Yekaterinburg"],
        "Romania":      ["Bucharest", "Cluj-Napoca"],
        "Slovakia":     ["Bratislava", "Kosice"],
        "Croatia":      ["Zagreb", "Split"],
        "Serbia":       ["Belgrade", "Novi Sad"],
    },
}

CONTINENT_MAP = {
    "Western Europe": "Europe",
    "Eastern Europe": "Europe",
    "North America": "North America",
    "East Asia": "Asia",
    "South Asia": "Asia",
    "Middle East": "Asia/Middle East",
    "Oceania": "Oceania",
    "Latin America": "Latin America",
    "Africa": "Africa",
}

# Source weights (North America + Europe heavy, reflecting actual market)
REGION_WEIGHTS = {
    "Western Europe":  0.30,
    "North America":   0.28,
    "East Asia":       0.14,
    "Oceania":         0.06,
    "Eastern Europe":  0.06,
    "Latin America":   0.05,
    "Middle East":     0.04,
    "South Asia":      0.04,
    "Africa":          0.03,
}

DISCIPLINES = {
    "life sciences":               0.22,
    "health / medicine":           0.17,
    "ecology / environment / climate": 0.10,
    "computer science / AI":       0.14,
    "physical sciences":           0.12,
    "engineering":                 0.10,
    "social sciences":             0.06,
    "economics":                   0.04,
    "interdisciplinary":           0.05,
}

SOURCES = {
    "EURAXESS":          {"weight": 0.20, "regions": ["Western Europe", "Eastern Europe"]},
    "Nature Careers":    {"weight": 0.18, "regions": None},  # global
    "HigherEdJobs":      {"weight": 0.16, "regions": ["North America"]},
    "Academic Positions": {"weight": 0.12, "regions": ["Western Europe", "Eastern Europe", "North America"]},
    "jobs.ac.uk":        {"weight": 0.08, "regions": ["Western Europe"]},
    "FindAPostDoc":      {"weight": 0.08, "regions": None},
    "Institution Website": {"weight": 0.10, "regions": None},
    "ResearchGate Jobs": {"weight": 0.04, "regions": None},
    "JREC-IN":           {"weight": 0.04, "regions": ["East Asia"]},
}

SALARY_BY_REGION = {
    "Western Europe":  {"min": 28000, "max": 65000, "currency": "EUR", "rate": 1.08, "listed_prob": 0.72},
    "North America":   {"min": 42000, "max": 85000, "currency": "USD", "rate": 1.00, "listed_prob": 0.58},
    "East Asia":       {"min": 15000, "max": 55000, "currency": "USD", "rate": 1.00, "listed_prob": 0.45},
    "Oceania":         {"min": 55000, "max": 90000, "currency": "AUD", "rate": 0.65, "listed_prob": 0.82},
    "Eastern Europe":  {"min": 12000, "max": 30000, "currency": "EUR", "rate": 1.08, "listed_prob": 0.55},
    "Latin America":   {"min":  8000, "max": 22000, "currency": "USD", "rate": 1.00, "listed_prob": 0.38},
    "Middle East":     {"min": 25000, "max": 70000, "currency": "USD", "rate": 1.00, "listed_prob": 0.48},
    "South Asia":      {"min":  5000, "max": 18000, "currency": "USD", "rate": 1.00, "listed_prob": 0.35},
    "Africa":          {"min":  6000, "max": 20000, "currency": "USD", "rate": 1.00, "listed_prob": 0.30},
}

CONTRACT_BY_REGION = {
    "Western Europe":  {"mean_months": 30, "sd": 12, "types": ["fixed-term", "fixed-term", "fixed-term", "permanent-track"]},
    "North America":   {"mean_months": 24, "sd": 8,  "types": ["fixed-term", "fixed-term", "at-will"]},
    "East Asia":       {"mean_months": 24, "sd": 10, "types": ["fixed-term", "fixed-term", "renewable"]},
    "Oceania":         {"mean_months": 24, "sd": 8,  "types": ["fixed-term", "fixed-term"]},
    "Eastern Europe":  {"mean_months": 18, "sd": 8,  "types": ["fixed-term", "project-based"]},
    "Latin America":   {"mean_months": 18, "sd": 10, "types": ["fixed-term", "fellowship"]},
    "Middle East":     {"mean_months": 24, "sd": 10, "types": ["fixed-term", "renewable"]},
    "South Asia":      {"mean_months": 24, "sd": 10, "types": ["fellowship", "fixed-term"]},
    "Africa":          {"mean_months": 18, "sd": 8,  "types": ["fellowship", "fixed-term", "project-based"]},
}

COST_OF_LIVING = {
    # Numbeo-based approximate COL indices (NYC=100)
    "United States": 95, "Canada": 78, "United Kingdom": 82, "Germany": 68, "France": 72,
    "Netherlands": 74, "Switzerland": 118, "Sweden": 82, "Denmark": 95, "Belgium": 71,
    "Austria": 70, "Finland": 74, "Norway": 102, "Italy": 65, "Spain": 58, "Portugal": 50,
    "Australia": 82, "New Zealand": 76, "Japan": 72, "South Korea": 65, "China": 48,
    "Singapore": 88, "Hong Kong": 92, "Taiwan": 55, "Israel": 85, "UAE": 78,
    "Saudi Arabia": 58, "Turkey": 35, "Qatar": 72, "Iran": 20,
    "Brazil": 38, "Mexico": 40, "Argentina": 30, "Chile": 45, "Colombia": 35,
    "South Africa": 35, "Nigeria": 28, "Kenya": 30, "Egypt": 22,
    "India": 25, "Pakistan": 20, "Bangladesh": 18,
    "Poland": 48, "Czech Republic": 52, "Hungary": 42, "Russia": 35,
    "Romania": 38, "Slovakia": 46,
}

SKILLS_BY_DISCIPLINE = {
    "life sciences":   ["Python", "R", "statistics", "bioinformatics", "sequencing", "wet lab", "microscopy", "data analysis"],
    "health / medicine": ["statistics", "R", "Python", "data analysis", "modeling", "wet lab", "machine learning"],
    "ecology / environment / climate": ["R", "Python", "statistics", "GIS", "remote sensing", "fieldwork", "modeling", "data analysis"],
    "computer science / AI": ["Python", "machine learning", "AI", "statistics", "Linux", "data analysis", "modeling"],
    "physical sciences": ["Python", "MATLAB", "statistics", "modeling", "data analysis", "Linux"],
    "engineering": ["Python", "MATLAB", "modeling", "data analysis", "machine learning", "Linux"],
    "social sciences": ["R", "statistics", "Python", "data analysis", "GIS"],
    "economics": ["R", "statistics", "Python", "data analysis", "MATLAB"],
    "interdisciplinary": ["Python", "R", "statistics", "data analysis", "machine learning", "GIS", "modeling"],
}

INSTITUTION_SUFFIXES = [
    "University", "Institute of Technology", "Research Institute",
    "Academy of Sciences", "Graduate School", "School of Medicine",
    "Cancer Research Center", "National Laboratory", "Institute", "Foundation",
]

FAMOUS_INSTITUTIONS = {
    "United States": ["Harvard University", "MIT", "Stanford University", "Johns Hopkins University",
                      "University of California Berkeley", "Yale University", "Columbia University",
                      "University of Michigan", "Duke University", "University of Washington",
                      "UCSF", "Princeton University", "Cornell University", "NIH", "Broad Institute"],
    "United Kingdom": ["University of Oxford", "University of Cambridge", "Imperial College London",
                       "UCL", "University of Edinburgh", "University of Manchester", "King's College London"],
    "Germany": ["Max Planck Institute", "Helmholtz Association", "Leibniz Institute",
                "Charité Berlin", "Technical University Munich", "Heidelberg University"],
    "France": ["CNRS", "INSERM", "Pasteur Institute", "Sorbonne University", "École Polytechnique",
                "CEA", "Paris-Saclay University"],
    "Switzerland": ["ETH Zurich", "EPFL", "University of Basel", "University of Bern"],
    "Netherlands": ["Leiden University", "Utrecht University", "Erasmus University Rotterdam",
                    "Radboud University", "Wageningen University"],
    "China": ["Peking University", "Tsinghua University", "Fudan University",
              "Chinese Academy of Sciences", "Zhejiang University", "USTC"],
    "Japan": ["University of Tokyo", "Kyoto University", "Osaka University", "RIKEN",
              "Tohoku University", "Nagoya University"],
    "Australia": ["Australian National University", "University of Melbourne", "University of Sydney",
                  "University of Queensland", "Monash University", "CSIRO"],
    "Canada": ["University of Toronto", "McGill University", "University of British Columbia",
               "University of Alberta", "University of Waterloo"],
    "South Korea": ["Seoul National University", "KAIST", "POSTECH", "Yonsei University"],
    "Singapore": ["National University of Singapore", "Nanyang Technological University", "A*STAR"],
}

TITLE_TEMPLATES = {
    "life sciences": [
        "Postdoctoral Researcher in Molecular Biology",
        "Postdoctoral Fellow – Cell Biology and Genomics",
        "Research Associate in Biochemistry",
        "Postdoc in Structural Biology",
        "Postdoctoral Position in Neuroscience",
        "Research Fellow in Immunology",
        "Postdoctoral Scientist – Microbiology",
        "Postdoc Researcher in Cancer Biology",
        "Postdoctoral Associate in Developmental Biology",
        "Research Scientist (Postdoc) – Proteomics",
    ],
    "health / medicine": [
        "Postdoctoral Researcher in Epidemiology",
        "Research Associate in Clinical Trials",
        "Postdoc in Biomedical Sciences",
        "Postdoctoral Fellow – Translational Medicine",
        "Research Fellow in Public Health",
        "Postdoc in Pharmacology",
        "Postdoctoral Scientist in Neurological Disorders",
        "Postdoc – Population Health Research",
        "Research Associate in Precision Medicine",
        "Postdoctoral Researcher in Cardiovascular Research",
    ],
    "ecology / environment / climate": [
        "Postdoctoral Researcher in Climate Science",
        "Postdoc in Ecology and Conservation Biology",
        "Research Fellow – Environmental Science",
        "Postdoctoral Associate in Biodiversity Research",
        "Postdoc in Remote Sensing and Land Use",
        "Research Scientist in Marine Ecology",
        "Postdoctoral Researcher in Atmospheric Science",
        "Postdoc in Forest Ecosystem Modeling",
        "Research Fellow in Environmental Toxicology",
        "Postdoc in Global Change Biology",
    ],
    "computer science / AI": [
        "Postdoctoral Researcher in Machine Learning",
        "Research Fellow in Artificial Intelligence",
        "Postdoc in Natural Language Processing",
        "Postdoctoral Associate – Computer Vision",
        "Research Scientist in Deep Learning",
        "Postdoc in Computational Neuroscience",
        "Postdoctoral Researcher in Cybersecurity",
        "Research Fellow – Human-Computer Interaction",
        "Postdoc in Robotics and Autonomous Systems",
        "Postdoctoral Researcher in Data Science",
    ],
    "physical sciences": [
        "Postdoctoral Researcher in Astrophysics",
        "Research Associate in Condensed Matter Physics",
        "Postdoc in Quantum Computing",
        "Postdoctoral Fellow in Chemical Physics",
        "Research Scientist – Photonics",
        "Postdoc in Particle Physics",
        "Postdoctoral Researcher in Materials Chemistry",
        "Research Associate in Theoretical Physics",
        "Postdoc in Nanoscience",
        "Postdoctoral Researcher in Organic Chemistry",
    ],
    "engineering": [
        "Postdoctoral Researcher in Biomedical Engineering",
        "Research Fellow in Civil Engineering",
        "Postdoc in Electrical Engineering",
        "Postdoctoral Associate in Mechanical Engineering",
        "Research Scientist in Chemical Engineering",
        "Postdoc in Aerospace Engineering",
        "Postdoctoral Researcher in Environmental Engineering",
        "Research Associate in Structural Engineering",
        "Postdoc in Nanotechnology",
        "Postdoctoral Researcher in Materials Science",
    ],
    "social sciences": [
        "Postdoctoral Researcher in Sociology",
        "Research Fellow in Political Science",
        "Postdoc in Anthropology",
        "Postdoctoral Associate in Psychology",
        "Research Scientist in Cognitive Science",
        "Postdoc in Organizational Behavior",
        "Postdoctoral Researcher in Education Research",
        "Research Fellow in Communication Studies",
        "Postdoc in Gender Studies",
        "Postdoctoral Researcher in Urban Studies",
    ],
    "economics": [
        "Postdoctoral Researcher in Economics",
        "Research Fellow in Econometrics",
        "Postdoc in Behavioral Economics",
        "Postdoctoral Associate in Development Economics",
        "Research Scientist in Labor Economics",
        "Postdoc in Environmental Economics",
        "Postdoctoral Researcher in Health Economics",
        "Research Fellow in Financial Economics",
        "Postdoc in Public Economics",
        "Postdoctoral Researcher in International Trade",
    ],
    "interdisciplinary": [
        "Postdoctoral Researcher – Interdisciplinary Research Program",
        "Research Fellow in Complexity Science",
        "Postdoc in Computational Social Science",
        "Postdoctoral Associate in Systems Biology",
        "Research Scientist in Digital Humanities",
        "Postdoc in Sustainability Science",
        "Postdoctoral Researcher in One Health",
        "Research Fellow in Science and Technology Studies",
        "Postdoc in Bioethics and Policy",
        "Postdoctoral Researcher in Translational Neuroscience",
    ],
}

FULL_TEXT_TEMPLATES = {
    "life sciences": """
{institution} invites applications for a Postdoctoral Researcher position in the Department of {dept}.
The successful candidate will join a dynamic research group focused on {research_focus}.

Position overview:
This is a {contract_length}-month fixed-term position{salary_sentence}. The postdoc will contribute to a well-funded project examining {research_focus} using state-of-the-art molecular biology approaches.

Responsibilities:
- Design and execute experiments in {research_focus}
- Analyze sequencing and omics data using bioinformatics tools
- Perform wet lab experiments including cell culture, PCR, western blot, and microscopy
- Publish findings in high-impact peer-reviewed journals (minimum 2 first-author papers expected)
- Contribute to grant writing and project management
- Mentor junior lab members and PhD students
- Present work at national and international conferences

Required qualifications:
- PhD in molecular biology, biochemistry, cell biology, or a closely related field
- Demonstrated expertise in wet lab techniques
- Proficiency in R or Python for data analysis
- Strong publication record
- Excellent written and oral communication skills in English

Desirable skills:
- Experience with single-cell sequencing or spatial transcriptomics
- Knowledge of bioinformatics pipelines and Linux environments
- Experience with statistical modeling
- Collaborative mindset and ability to work in interdisciplinary teams

Conditions:
{benefits_text}
{visa_text}

Application deadline: {deadline}
Start date: {start_date}

To apply, send a cover letter, CV, list of publications, and contact details of three referees to {contact_email}.
""",

    "computer science / AI": """
We are seeking a talented Postdoctoral Researcher to join our group in {research_focus} at {institution}.

This position is funded by a prestigious grant and offers an exciting opportunity to work at the frontier of {research_focus}.

Duration and salary:
{contract_length} months{salary_sentence}.

Research environment:
Our group has strong connections to industry and academic collaborators worldwide. We emphasize collaborative, interdisciplinary research and value diversity and inclusion.

Key responsibilities:
- Develop novel machine learning and AI algorithms for {research_focus}
- Implement and evaluate deep learning models using Python and PyTorch/TensorFlow
- Work with large-scale datasets on Linux-based HPC clusters
- Publish results in top-tier venues (NeurIPS, ICML, ICLR, Nature, Science)
- Collaborate with interdisciplinary research teams
- Contribute to grant applications and project management
- Travel to conferences and workshops internationally

Requirements:
- PhD in computer science, machine learning, statistics, or related field
- Strong programming skills in Python; experience with machine learning frameworks
- Demonstrated track record of publications in competitive venues
- Experience with statistical analysis and data visualization
- Proficiency in Linux and HPC environments

Preferred:
- Experience with natural language processing, computer vision, or reinforcement learning
- Knowledge of ethical AI and responsible machine learning
- Experience with remote sensing or GIS data (for environmental AI applications)

Benefits and conditions:
{benefits_text}
{visa_text}

Applications reviewed on a rolling basis. Start date flexible.
Contact: {contact_email}
""",

    "ecology / environment / climate": """
{institution} is offering a Postdoctoral Fellowship in {research_focus}.

Project background:
This fellowship is part of a larger research program funded by {funding_body} to understand {research_focus} in the context of global change. The postdoc will have access to unique long-term datasets, remote sensing platforms, and field sites across multiple continents.

Position details:
{contract_length} months{salary_sentence}.

Core duties:
- Lead field campaigns and coordinate logistics across multiple study sites
- Analyze remote sensing imagery using GIS tools (ArcGIS, QGIS, Google Earth Engine)
- Develop statistical and process-based models in R and Python
- Publish findings in journals such as Global Change Biology, Nature Ecology & Evolution, Science
- Participate in fieldwork (up to 30% travel may be required)
- Collaborate with government agencies, NGOs, and local communities
- Contribute to synthesis papers and policy briefs
- Participate in interdisciplinary meetings

Qualifications:
- PhD in ecology, environmental science, geography, or closely related field
- Strong quantitative and statistical analysis skills (R preferred)
- Experience with GIS and/or remote sensing
- Fieldwork experience preferred
- Ability to work both independently and collaboratively

Benefits:
{benefits_text}
{visa_text}

We particularly encourage applications from candidates from underrepresented groups in STEM.
Contact: {contact_email}
""",

    "health / medicine": """
A Postdoctoral Researcher position is available at {institution} in the area of {research_focus}.

The position is embedded within the {dept} and offers training opportunities in translational research.

Contract: {contract_length} months{salary_sentence}.

Duties and responsibilities:
- Design and conduct clinical or population-based studies related to {research_focus}
- Perform statistical analyses of large biomedical datasets using R and Python
- Apply machine learning and predictive modeling methods
- Collaborate with clinical partners and patient advocacy groups
- Write research reports, manuscripts, and grant applications
- Present work at conferences and engage with stakeholders
- Mentor graduate students

Requirements:
- PhD in epidemiology, public health, biostatistics, or biomedical sciences
- Strong statistical background; proficiency in R or Stata
- Experience with clinical trial design or observational studies
- Published peer-reviewed work in relevant area
- Familiarity with ethical standards in human subjects research

Benefits:
{benefits_text}
{visa_text}

This position supports career development and provides mentorship toward independence.
Applications: {contact_email}
""",

    "physical sciences": """
We invite applications for a Postdoctoral Research Fellow position in {research_focus} at {institution}.

The role is based in the Department of {dept} and contributes to a nationally funded program.

Duration: {contract_length} months{salary_sentence}.

Responsibilities:
- Perform theoretical and/or experimental research in {research_focus}
- Develop and implement computational models using Python and MATLAB
- Analyze experimental data using advanced statistical methods
- Write high-impact publications and present at international conferences
- Contribute to instrumentation development and data acquisition
- Collaborate with national laboratories and international partners

Requirements:
- PhD in physics, chemistry, materials science, or related field
- Strong mathematical background and computational skills (Python, MATLAB, Linux)
- Experience with simulation or modeling approaches
- Strong publication record
- Ability to work in a collaborative, international environment

{benefits_text}
{visa_text}

Start date: negotiable. Applications: {contact_email}
""",

    "engineering": """
Postdoctoral Research Position – {research_focus}
{institution}, Department of {dept}

We seek an exceptional postdoctoral researcher to contribute to our group's work on {research_focus}.

Contract details: {contract_length} months{salary_sentence}.

Role summary:
The successful candidate will lead research activities in {research_focus}, working at the intersection of computational modeling, experimental validation, and real-world application.

Responsibilities:
- Develop numerical models and simulation frameworks (Python, MATLAB, COMSOL or similar)
- Design, build, and test prototypes and experimental setups
- Analyze large engineering datasets using machine learning methods
- Publish findings and contribute to intellectual property development
- Supervise undergraduate and graduate student research projects
- Support grant applications and industry partnerships
- Collaborate across departments and institutions

Essential requirements:
- PhD in relevant engineering or applied science discipline
- Demonstrated research excellence with publications
- Strong computational and programming skills
- Project management experience preferred

Desirable:
- Experience with finite element modeling or CFD
- Industry collaboration experience
- Knowledge of machine learning in engineering contexts

{benefits_text}
{visa_text}

Applications to: {contact_email}
""",

    "social sciences": """
Postdoctoral Fellowship – {research_focus}
{institution}

We are pleased to announce a Postdoctoral Fellowship opportunity in {research_focus}.

Fellowship details: {contract_length} months{salary_sentence}.

Research context:
This fellowship is situated within a broader interdisciplinary research program exploring {research_focus}. The postdoc will benefit from a collegial and intellectually stimulating environment.

Responsibilities:
- Conduct original empirical and/or theoretical research in {research_focus}
- Collect and analyze qualitative and quantitative data
- Apply statistical methods in R or SPSS/Stata
- Write journal articles and contribute to book projects
- Present findings at conferences and public events
- Collaborate with community partners and policy stakeholders
- Teach one course per year (dependent on funding)

Qualifications:
- PhD in sociology, political science, anthropology, psychology, or related social science
- Strong methodological training
- Publication record commensurate with career stage
- Excellent academic writing in English

{benefits_text}
{visa_text}

We welcome applications from scholars from underrepresented backgrounds.
Contact: {contact_email}
""",

    "economics": """
Postdoctoral Researcher in {research_focus}
{institution} – {dept}

The {dept} at {institution} seeks a highly motivated Postdoctoral Researcher specializing in {research_focus}.

Position: {contract_length} months{salary_sentence}.

Duties:
- Conduct empirical research in {research_focus} using econometric methods
- Develop and apply statistical models in R, Stata, or Python
- Analyze large micro-level or macro-level datasets
- Produce high-quality working papers and peer-reviewed publications
- Present research at departmental seminars and academic conferences
- Contribute to collaborative research projects and grant proposals
- Support teaching activities as needed

Requirements:
- PhD in economics or a closely related quantitative field
- Expertise in econometrics and statistical analysis
- Proficiency in R, Stata, MATLAB, or Python
- Strong research agenda in {research_focus}
- Evidence of (or strong potential for) academic publication

{benefits_text}
{visa_text}

Applications to: {contact_email}
""",

    "interdisciplinary": """
Interdisciplinary Postdoctoral Fellowship – {research_focus}
{institution}

{institution} is offering an exciting interdisciplinary postdoctoral fellowship focused on {research_focus}.

Duration and remuneration: {contract_length} months{salary_sentence}.

About the fellowship:
This fellowship supports bold, curiosity-driven research at the intersection of multiple disciplines. The postdoc will have freedom to develop an independent research agenda while contributing to collaborative initiatives.

Core activities:
- Develop an original interdisciplinary research program in {research_focus}
- Collaborate across departments, schools, and external partners
- Apply mixed quantitative and qualitative methods
- Contribute to team publications and grant applications
- Engage with policymakers, practitioners, and the public
- Mentor graduate students and junior researchers
- Travel to partner institutions for collaborative visits

Required:
- PhD in a relevant discipline with demonstrated interdisciplinary work
- Strong publication record
- Evidence of collaboration across disciplinary boundaries
- Excellent communication and project management skills

{benefits_text}
{visa_text}

{institution} values diversity and strongly encourages applications from all backgrounds.
Contact: {contact_email}
""",
}

RESEARCH_FOCI = {
    "life sciences":   ["stem cell biology and regeneration", "cancer immunotherapy mechanisms",
                        "single-cell transcriptomics of development", "protein folding and misfolding diseases",
                        "CRISPR-based genome editing approaches", "microbiome and host-pathogen interactions",
                        "epigenetic regulation of gene expression", "neurodegenerative disease mechanisms",
                        "cell signaling and metabolic networks", "RNA biology and non-coding RNAs"],
    "health / medicine": ["cardiovascular disease prevention", "mental health and psychiatric disorders",
                          "infectious disease epidemiology", "precision oncology",
                          "health disparities and social determinants", "digital health and mHealth interventions",
                          "aging and geriatric medicine", "antimicrobial resistance",
                          "maternal and child health outcomes", "global health intervention design"],
    "ecology / environment / climate": ["climate change impacts on biodiversity", "carbon cycling in forest ecosystems",
                                        "species distribution modeling under climate change",
                                        "marine ecosystem dynamics and ocean acidification",
                                        "land use change and ecosystem services",
                                        "remote sensing of vegetation dynamics",
                                        "freshwater ecology and water quality",
                                        "pollinator decline and habitat restoration",
                                        "urban ecology and green infrastructure",
                                        "Arctic and alpine ecosystem responses to warming"],
    "computer science / AI": ["deep learning for medical image analysis",
                               "natural language processing and large language models",
                               "reinforcement learning for decision making",
                               "federated learning and privacy-preserving AI",
                               "AI for scientific discovery",
                               "graph neural networks for molecular property prediction",
                               "computer vision in remote sensing",
                               "human-AI interaction and explainability",
                               "quantum machine learning algorithms",
                               "AI safety and robustness"],
    "physical sciences": ["topological materials and quantum phenomena",
                          "ultrafast laser spectroscopy",
                          "quantum computing and quantum information",
                          "organic photovoltaics and solar energy",
                          "catalysis for green chemistry",
                          "astroparticle physics and dark matter detection",
                          "polymer chemistry and soft matter physics",
                          "surface science and nanoscale phenomena",
                          "theoretical chemistry and computational methods",
                          "exoplanet detection and characterization"],
    "engineering": ["soft robotics and bioinspired design",
                    "structural health monitoring and smart materials",
                    "additive manufacturing and 3D printing",
                    "hydrogen energy and fuel cells",
                    "autonomous vehicles and transportation systems",
                    "wearable sensors and bioelectronics",
                    "water treatment and membrane technology",
                    "earthquake engineering and resilient infrastructure",
                    "wireless communications and 5G/6G systems",
                    "microfluidics and lab-on-chip devices"],
    "social sciences": ["inequality and social stratification",
                        "political polarization and democratic backsliding",
                        "migration and integration",
                        "social determinants of mental health",
                        "digital media and public opinion formation",
                        "gender and intersectionality",
                        "education and social mobility",
                        "crime, justice, and incarceration",
                        "urban poverty and neighborhood effects",
                        "religion, culture, and identity"],
    "economics": ["income inequality and redistribution",
                  "environmental and climate economics",
                  "development economics and poverty traps",
                  "labor market dynamics and automation",
                  "behavioral economics and nudge interventions",
                  "health economics and insurance markets",
                  "trade policy and global value chains",
                  "financial markets and systemic risk",
                  "macroeconomic modeling and forecasting",
                  "innovation, technology adoption, and productivity"],
    "interdisciplinary": ["One Health and zoonotic disease spillover",
                          "sustainable food systems and nutrition security",
                          "science, technology, and innovation policy",
                          "climate change adaptation and social vulnerability",
                          "digital humanities and cultural analytics",
                          "complexity science and network theory",
                          "planetary health and ecosystem services",
                          "technology ethics and AI governance",
                          "urban resilience and smart cities",
                          "global health equity and decolonial research"],
}

DEPTS = {
    "life sciences": ["Molecular Biology", "Cell Biology", "Biochemistry", "Genetics", "Neuroscience", "Microbiology", "Physiology"],
    "health / medicine": ["Public Health", "Epidemiology", "Internal Medicine", "Oncology", "Psychiatry", "Pharmacology"],
    "ecology / environment / climate": ["Ecology and Evolution", "Environmental Sciences", "Geography", "Marine Biology", "Conservation Biology"],
    "computer science / AI": ["Computer Science", "Electrical Engineering", "Data Science", "Informatics", "Computational Science"],
    "physical sciences": ["Physics", "Chemistry", "Materials Science", "Astronomy", "Geosciences"],
    "engineering": ["Biomedical Engineering", "Mechanical Engineering", "Civil Engineering", "Electrical Engineering", "Chemical Engineering"],
    "social sciences": ["Sociology", "Political Science", "Anthropology", "Psychology", "Communication Studies"],
    "economics": ["Economics", "Business Economics", "Applied Economics", "Development Studies"],
    "interdisciplinary": ["Complexity Science", "Systems Biology", "Sustainability Science", "Innovation Studies"],
}

FUNDING_BODIES = {
    "Western Europe": ["European Research Council (ERC)", "Horizon Europe", "DFG", "ANR", "UKRI/EPSRC/BBSRC",
                       "NWO", "Swiss NSF", "Wellcome Trust", "FWF Austria"],
    "North America": ["NIH", "NSF", "CIHR", "NSERC", "SSHRC", "DOE", "DOD", "Howard Hughes Medical Institute"],
    "East Asia": ["NSFC", "JST", "NRF Korea", "MOST Taiwan", "A*STAR Singapore"],
    "Oceania": ["ARC", "NHMRC", "Royal Society of New Zealand"],
    "Latin America": ["FAPESP", "CNPq", "CONACYT", "CONICET"],
    "Africa": ["NRF South Africa", "African Union STI", "Wellcome Trust Africa"],
    "Middle East": ["ISF", "KAUST", "Qatar National Research Fund", "TÜBİTAK"],
    "South Asia": ["DST India", "SERB India", "DBT India", "UGC"],
    "Eastern Europe": ["Polish NCN", "Czech Science Foundation", "NKFIH Hungary"],
}

BENEFITS_BY_REGION = {
    "Western Europe": {
        "health": 0.92, "pension": 0.85, "parental": 0.80, "relocation": 0.70, "visa": 0.75,
        "text": "The position includes full health insurance, pension contributions under the university scheme, parental leave provisions, and a relocation allowance for candidates moving from abroad. Visa sponsorship is available for non-EU candidates."
    },
    "North America": {
        "health": 0.85, "pension": 0.55, "parental": 0.50, "relocation": 0.55, "visa": 0.80,
        "text": "The position comes with comprehensive health, dental, and vision insurance. Visa sponsorship (J-1 or H-1B) is available. A modest relocation allowance may be available for candidates from outside the region."
    },
    "East Asia": {
        "health": 0.70, "pension": 0.60, "parental": 0.45, "relocation": 0.65, "visa": 0.90,
        "text": "Health insurance is provided under the national scheme. The institution will assist with visa processing and provide housing support or a housing allowance. Relocation support is available for international candidates."
    },
    "Oceania": {
        "health": 0.88, "pension": 0.95, "parental": 0.78, "relocation": 0.72, "visa": 0.80,
        "text": "The university provides superannuation contributions (17%), access to health services, generous parental leave (up to 26 weeks), and a relocation allowance. Visa sponsorship (482/186) is available for eligible international applicants."
    },
    "Eastern Europe": {
        "health": 0.75, "pension": 0.60, "parental": 0.55, "relocation": 0.45, "visa": 0.60,
        "text": "Basic health coverage under national health insurance. Housing assistance may be available. Visa support available for non-EU citizens."
    },
    "Latin America": {
        "health": 0.50, "pension": 0.45, "parental": 0.35, "relocation": 0.30, "visa": 0.40,
        "text": "Salary paid as a research stipend/fellowship. National social security contributions included where applicable."
    },
    "Middle East": {
        "health": 0.80, "pension": 0.40, "parental": 0.35, "relocation": 0.85, "visa": 0.95,
        "text": "Comprehensive medical insurance provided. Housing allowance or subsidized accommodation available. Visa and iqama processing handled by the institution. Generous relocation package for international candidates."
    },
    "South Asia": {
        "health": 0.45, "pension": 0.40, "parental": 0.30, "relocation": 0.40, "visa": 0.55,
        "text": "Position comes with government-mandated benefits. Housing within campus available at subsidized rates."
    },
    "Africa": {
        "health": 0.40, "pension": 0.35, "parental": 0.30, "relocation": 0.35, "visa": 0.50,
        "text": "Fellowship includes basic health coverage. On-campus accommodation may be available. Visa support available for international researchers."
    },
}


def get_institution(country, discipline):
    """Return a realistic institution name for a given country."""
    famous = FAMOUS_INSTITUTIONS.get(country, [])
    if famous and random.random() < 0.45:
        return random.choice(famous)
    # generic
    prefix = random.choice(["National", "State", "Royal", "Federal", "Metropolitan",
                             country.split()[0], "Central", "New", "Applied", "Advanced"])
    suffix = random.choice(INSTITUTION_SUFFIXES)
    return f"{prefix} {suffix}"


def generate_salary(region, discipline):
    """Generate salary details for a given region."""
    cfg = SALARY_BY_REGION[region]
    listed = random.random() < cfg["listed_prob"]
    if not listed:
        return {
            "salary_listed": False, "salary_raw": None,
            "salary_min": None, "salary_max": None,
            "salary_currency": None, "salary_period": "annual",
            "annual_salary_usd": None,
        }
    lo = cfg["min"] + np.random.normal(0, cfg["min"] * 0.10)
    hi = lo + random.uniform(cfg["max"] * 0.05, cfg["max"] * 0.30)
    lo, hi = max(lo, cfg["min"] * 0.7), min(hi, cfg["max"] * 1.2)
    lo, hi = round(lo, -2), round(hi, -2)
    curr = cfg["currency"]
    raw = f"{curr} {lo:,.0f} – {hi:,.0f} per year"
    mid_usd = ((lo + hi) / 2) * cfg["rate"]
    return {
        "salary_listed": True,
        "salary_raw": raw,
        "salary_min": lo,
        "salary_max": hi,
        "salary_currency": curr,
        "salary_period": "annual",
        "annual_salary_usd": round(mid_usd, -2),
    }


def generate_contract(region):
    """Generate contract details for a given region."""
    cfg = CONTRACT_BY_REGION[region]
    months = max(6, int(np.random.normal(cfg["mean_months"], cfg["sd"])))
    months = min(months, 60)
    ctype = random.choice(cfg["types"])
    return {"contract_length_months": months, "contract_type": ctype, "full_time_part_time": "full-time"}


SKILL_PATTERNS_EXTRACT = {
    "Python":           r"\bPython\b",
    "R":                r"\bR\b(?![\w-])",
    "MATLAB":           r"\bMATLAB\b",
    "Linux":            r"\bLinux\b|\bUnix\b|\bHPC\b",
    "statistics":       r"\bstatistic(s|al)?\b",
    "machine learning": r"\bmachine.learning\b|\bML\b(?!\w)",
    "AI":               r"\bartificial.intelligence\b|\bAI\b(?!\w)(?<!\w)",
    "bioinformatics":   r"\bbioinfomatics?\b|\bbioinformatics\b",
    "sequencing":       r"\bsequencing\b|\bNGS\b|\bRNA.?seq\b|\bscRNA\b",
    "GIS":              r"\bGIS\b|Geographic Information",
    "remote sensing":   r"\bremote.sensing\b|\bsatellite.imag\b",
    "fieldwork":        r"\bfieldwork\b|\bfield.work\b|\bfield.site\b",
    "wet lab":          r"\bwet.lab\b|\bcell.culture\b|\bwestern.blot\b",
    "microscopy":       r"\bmicroscopy\b|\bconfocal\b",
    "modeling":         r"\bmodell?ing\b|\bsimulation\b",
    "data analysis":    r"\bdata.anal\w+\b|\bdata.science\b",
}

def extract_skills(text, discipline):
    """Binary skill extraction from full text using word-boundary patterns."""
    result = {}
    for skill, pattern in SKILL_PATTERNS_EXTRACT.items():
        result[f"skill_{skill.lower().replace(' ', '_')}"] = bool(
            re.search(pattern, text, re.IGNORECASE)
        )
    return result


def extract_job_expectations(text):
    """Binary extraction of job expectation indicators."""
    checks = {
        "publication_expectation_mentioned": r"\bpubli(sh|cation)\b",
        "teaching_mentioned": r"\bteach(ing|er)?\b",
        "mentoring_mentioned": r"\bmentor(ing|ship)?\b",
        "grant_writing_mentioned": r"\bgrant.writing\b|funding.appli",
        "project_management_mentioned": r"\bproject.manag\b",
        "collaboration_mentioned": r"\bcollabor\b",
        "interdisciplinary_mentioned": r"\binterdisciplin\b|cross.disciplin",
        "travel_mentioned": r"\btravel\b|conference|workshop",
        "fieldwork_mentioned": r"\bfieldwork\b|field.work|field.site|field.campaign",
    }
    return {k: bool(re.search(v, text, re.IGNORECASE)) for k, v in checks.items()}


def extract_employment_indicators(text, region):
    """Extract binary employment condition indicators."""
    cfg = BENEFITS_BY_REGION[region]
    return {
        "benefits_mentioned": random.random() < (cfg["health"] + cfg["pension"]) / 2,
        "health_insurance_mentioned": random.random() < cfg["health"],
        "pension_mentioned": random.random() < cfg["pension"],
        "parental_leave_mentioned": random.random() < cfg["parental"],
        "relocation_support_mentioned": random.random() < cfg["relocation"],
        "visa_support_mentioned": random.random() < cfg["visa"],
    }


def make_salary_sentence(salary_info, listed):
    if not listed:
        return " (salary not listed)"
    return f", salary {salary_info['salary_raw']}"


def generate_ad(idx, year_range=(2020, 2025)):
    """Generate one synthetic job ad."""
    rng = random.Random(idx)
    np_rng = np.random.default_rng(idx)

    # geography
    region = rng.choices(list(REGION_WEIGHTS.keys()), weights=list(REGION_WEIGHTS.values()))[0]
    country = rng.choice(list(REGION_COUNTRY_CITY[region].keys()))
    city = rng.choice(REGION_COUNTRY_CITY[region][country])

    # discipline
    discipline = rng.choices(list(DISCIPLINES.keys()), weights=list(DISCIPLINES.values()))[0]

    # institution
    institution = get_institution(country, discipline)

    # source
    # filter sources by region affinity
    source_candidates = {}
    for s, cfg in SOURCES.items():
        if cfg["regions"] is None or region in cfg["regions"]:
            source_candidates[s] = cfg["weight"]
        else:
            source_candidates[s] = cfg["weight"] * 0.2
    source = rng.choices(list(source_candidates.keys()), weights=list(source_candidates.values()))[0]

    # date
    year = rng.randint(year_range[0], year_range[1])
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    posting_date = datetime(year, month, day)

    # title
    title = rng.choice(TITLE_TEMPLATES[discipline])

    # research focus, dept, funding
    research_focus = rng.choice(RESEARCH_FOCI[discipline])
    dept = rng.choice(DEPTS[discipline])
    funding_body = rng.choice(FUNDING_BODIES.get(region, ["National Research Foundation"]))

    # salary
    salary = generate_salary(region, discipline)
    # contract
    contract = generate_contract(region)

    # build full text
    salary_sentence = make_salary_sentence(salary, salary["salary_listed"])
    benefits_cfg = BENEFITS_BY_REGION[region]
    benefits_text = benefits_cfg["text"]
    visa_text = ""
    if benefits_cfg["visa"] > 0.5:
        visa_text = "Visa sponsorship is available for international candidates."
    deadline_days = rng.randint(20, 90)
    deadline = (posting_date + timedelta(days=deadline_days)).strftime("%B %d, %Y")
    start_date = (posting_date + timedelta(days=deadline_days + rng.randint(30, 90))).strftime("%B %Y")
    contact_email = f"postdoc-applications@{institution.lower().replace(' ', '-')[:20].rstrip('-')}.{rng.choice(['edu', 'ac.uk', 'de', 'fr', 'nl', 'au', 'org'])}"

    template_key = discipline
    if template_key not in FULL_TEXT_TEMPLATES:
        template_key = "interdisciplinary"

    full_text = FULL_TEXT_TEMPLATES[template_key].format(
        institution=institution,
        dept=dept,
        research_focus=research_focus,
        contract_length=contract["contract_length_months"],
        salary_sentence=salary_sentence,
        benefits_text=benefits_text,
        visa_text=visa_text,
        deadline=deadline,
        start_date=start_date,
        contact_email=contact_email,
        funding_body=funding_body,
    ).strip()

    # extract structured indicators
    skills = extract_skills(full_text, discipline)
    expectations = extract_job_expectations(full_text)
    employment = extract_employment_indicators(full_text, region)

    # cost of living
    col_idx = COST_OF_LIVING.get(country, 50)
    adj_salary = None
    if salary["annual_salary_usd"]:
        adj_salary = round(salary["annual_salary_usd"] / (col_idx / 100), -2)

    row = {
        # core metadata
        "source": source,
        "source_type": "synthetic",
        "scrape_date": datetime(2026, 4, 7).strftime("%Y-%m-%d"),
        "posting_date": posting_date.strftime("%Y-%m-%d"),
        "year": year,
        "title": title,
        "institution": institution,
        "city": city,
        "country": country,
        "region": region,
        "continent_region": CONTINENT_MAP[region],
        "url": f"https://{source.lower().replace(' ', '-').replace('/', '-')}.example.com/job/{idx:06d}",

        # full text
        "full_text": full_text,
        "salary_text": salary["salary_raw"] or "",
        "contract_text": f"{contract['contract_length_months']}-month {contract['contract_type']} position",
        "benefits_text": benefits_text,
        "visa_text": visa_text,
        "responsibilities_text": "",
        "qualifications_text": "",
        "research_area_text": research_focus,

        # salary
        "salary_listed": salary["salary_listed"],
        "salary_raw": salary["salary_raw"],
        "salary_min": salary["salary_min"],
        "salary_max": salary["salary_max"],
        "salary_currency": salary["salary_currency"],
        "salary_period": salary["salary_period"],
        "annual_salary_usd": salary["annual_salary_usd"],

        # contract
        "contract_length_months": contract["contract_length_months"],
        "contract_type": contract["contract_type"],
        "full_time_part_time": contract["full_time_part_time"],

        # employment conditions
        **employment,

        # expectations
        **expectations,

        # disciplines / themes
        "discipline": discipline,

        # COL
        "cost_of_living_index": col_idx,
        "adjusted_salary_usd": adj_salary,

        # quality control
        "extraction_confidence": "high",
        "duplicate_group_id": None,
    }
    row.update(skills)
    return row


def generate_dataset(n=5000, year_range=(2020, 2025), output_path=None):
    """Generate n synthetic job ads and return as DataFrame."""
    print(f"[synthetic] Generating {n} job ads for {year_range[0]}–{year_range[1]}...")
    rows = [generate_ad(i, year_range=year_range) for i in range(n)]
    df = pd.DataFrame(rows)

    # dedup simulation
    df["duplicate_group_id"] = None

    if output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        df.to_csv(output_path, index=False)
        print(f"[synthetic] Saved {len(df)} rows → {output_path}")

    return df


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data_raw/synthetic_postdoc_ads.csv")
    parser.add_argument("--n", type=int, default=5000)
    args = parser.parse_args()
    df = generate_dataset(n=args.n, output_path=args.output)
    print(df[["year", "region", "country", "discipline", "salary_listed", "annual_salary_usd"]].head(10))
    print(f"\nRegion distribution:\n{df['region'].value_counts()}")
