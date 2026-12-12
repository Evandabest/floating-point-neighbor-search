"""Build a PDF with the locally cached TeX subset on macOS.

Text and equations come from report.tex or charts.tex (selected by the argument). This fallback replaces only
the preamble: 12 pt Times New Roman, 24 pt body leading, native XeTeX fonts,
and breakable printed URLs. It adds a native PDF link for the project URL; other printed URLs are plain text. Use standard XeLaTeX
for a portable build with hyperlinks and the conventional package preamble.
"""
from pathlib import Path
import subprocess
import tempfile
import shutil
import sys
p=Path(__file__).resolve().parent
font_dir = Path(tempfile.mkdtemp(prefix="csc301-report-fonts-"))
stem = sys.argv[1] if len(sys.argv) > 1 else 'report'
if stem not in {'report', 'charts'}:
 raise SystemExit('Use report or charts')
s=(p/f'{stem}.tex').read_text()
for name,real in [('tnr','Times New Roman'),('tnrb','Times New Roman Bold'),('tnri','Times New Roman Italic'),('mono','Courier New')]:
 shutil.copyfile(f'/System/Library/Fonts/Supplemental/{real}.ttf',font_dir / f'{name}.ttf')
pre=r'''\documentclass[11pt,letterpaper]{article}
\usepackage[margin=1in]{geometry}
\usepackage{lmodern}
\usepackage{amsmath,graphicx,booktabs,array}
\input{ot1lmr.fd}
\DeclareFontShape{OT1}{lmr}{m}{n}{<->rm-lmr10}{}
\input{omllmm.fd}
\input{omslmsy.fd}
\DeclareFontShape{OML}{lmm}{m}{it}{<->lmmi10}{}
\DeclareFontShape{OML}{lmm}{b}{it}{<->lmmib10}{}
\DeclareFontShape{OMS}{lmsy}{m}{n}{<->lmsy10}{}
\DeclareFontEncoding{TU}{}{}
\DeclareFontFamily{TU}{tnr}{}
\DeclareFontShape{TU}{tnr}{m}{n}{<-> "[/tmp/csc301-tnr.ttf]:mapping=tex-text;"}{}
\DeclareFontShape{TU}{tnr}{b}{n}{<-> "[/tmp/csc301-tnrb.ttf]:mapping=tex-text;"}{}
\DeclareFontShape{TU}{tnr}{bx}{n}{<->ssub*tnr/b/n}{}
\DeclareFontShape{TU}{tnr}{m}{it}{<-> "[/tmp/csc301-tnri.ttf]:mapping=tex-text;"}{}
\renewcommand{\encodingdefault}{TU}
\renewcommand{\rmdefault}{tnr}
\renewcommand{\familydefault}{tnr}
\renewcommand{\ttdefault}{lmtt}
\DeclareFontFamily{TU}{lmtt}{}
\DeclareFontShape{TU}{lmtt}{m}{n}{<-> "[/tmp/csc301-mono.ttf]"}{}
\makeatletter
\renewcommand\normalsize{\@setfontsize\normalsize{12}{14.5}\abovedisplayskip 10pt plus 2pt minus 5pt\belowdisplayskip\abovedisplayskip\abovedisplayshortskip 0pt plus 3pt\belowdisplayshortskip 6pt plus 3pt minus 3pt}
\makeatother
\newcommand{\doublespacing}{\renewcommand{\baselinestretch}{1.655}\normalsize}
\newcommand{\singlespacing}{\renewcommand{\baselinestretch}{1}\normalsize}
\newenvironment{singlespace}{\singlespacing}{}
\def\pathchars#1{\ifx#1\relax\else#1\allowbreak\expandafter\pathchars\fi}
\newcommand{\url}[1]{\begingroup\small\ttfamily\expandafter\pathchars\detokenize{#1}\relax\endgroup}
\let\path\url
\newcommand{\href}[2]{\leavevmode\special{pdf:ann width 460pt height 11pt depth 3pt << /Subtype /Link /Border [0 0 0] /A << /S /URI /URI (#1) >> >>}#2}
\setlength{\parindent}{0.3in}
\setlength{\parskip}{0pt}
\setlength{\emergencystretch}{2em}
\normalfont
\doublespacing
'''
for name in ['tnr','tnrb','tnri','mono']:
 pre=pre.replace(f'/tmp/csc301-{name}.ttf', str(font_dir / f'{name}.ttf'))
s=pre+s[s.index('\\title{'):]

(p/'.report-preview.tex').write_text(s)

try:
 subprocess.run(['tectonic','--only-cached','--keep-logs','.report-preview.tex'],cwd=p,check=True)
 shutil.copyfile(p/'.report-preview.pdf',p/f'{stem}.pdf')
 print('Built',p/f'{stem}.pdf')
finally:
 shutil.rmtree(font_dir)
 for suffix in ['tex','pdf','log','aux','xdv']:
  (p/f'.report-preview.{suffix}').unlink(missing_ok=True)
