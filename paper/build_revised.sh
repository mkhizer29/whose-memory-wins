#!/bin/sh
# Builds Whose_Memory_Wins_Revised.docx: helper code from build_paper.js (lines 1-76, with every table
# kept on one page) + content_revised.js. The original build_paper.js is not modified.
cd "$(dirname "$0")"
head -n 76 build_paper.js \
  | sed 's/alignment: j === 0 ? AlignmentType.LEFT : AlignmentType.CENTER,/alignment: j === 0 ? AlignmentType.LEFT : AlignmentType.CENTER, keepNext: true, keepLines: true,/' \
  > build_paper_revised.js
cat content_revised.js >> build_paper_revised.js
node build_paper_revised.js
