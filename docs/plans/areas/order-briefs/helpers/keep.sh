#!/bin/bash
# 일꾼 사본에만 있는 것을 패치로 담는다: keep.sh <작업> ...
cd /home/user/FOMS; W=docs/plans/areas/order-briefs/wip; mkdir -p $W
for t in "$@"; do
  c=/tmp/order-$t; [ -d $c/.git ] || continue
  { echo "# base $(git -C $c rev-parse HEAD)"
    git -C $c diff HEAD
    git -C $c ls-files --others --exclude-standard | while read -r f; do git -C $c diff --no-index -- /dev/null "$f"; done
  } > $W/$t.patch
  for m in /tmp/order-$t-memo.md; do [ -f $m ] && cp $m $W/$t-memo.md; done
done
wc -l $W/*
