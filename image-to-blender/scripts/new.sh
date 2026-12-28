#!/bin/zsh
# 作業フォルダを作り, ひな形のコードを写す。使い方: new.sh <作業フォルダ> <person|object>
A=${0:a:h}/../assets; mkdir -p $1/{code,ref,out,cache} || exit 1
[[ -e $1/code/scene.py ]] && { echo "$1/code に前のコードがある。上書きしないで止めた。続きならそのまま使う"; exit 1; }
cp $A/kit/*.py $A/$2/*.py $1/code/ && echo "$1 を作った"
