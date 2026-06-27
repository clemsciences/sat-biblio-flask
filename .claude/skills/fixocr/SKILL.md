---
name: fixocr
description: Corrige un texte océrisé.
---

Corrige le texte mentionné. Identifie bien la langue. Le texte a été océrisé mais il est inutilisable en pratique.
Le texte provient certainement d'une édition d'une société savante. En l'occurrence de la Société archéologique de Touraine.
Corrige le texte afin qu'il soit lisible par un humain dans une orthographe française académique.
Conserve une copie du texte initial dans un dossier nommé "fixes" qui se situe au même niveau que la texte donné à corriger.
Le fichier initial doit contenir le texte corrigé.
Et ajoute dans le même dossier un fichier dont le nom reprend le nom du fichier original sans l'extention de fichier et se termine par "-fix-summarization.md".
Toutes les commandes effectués à l'aide de sed doivent être écrits dans un fichier dans le même dossier et avec un nom qui reprend le nom du fichier original sans l'extenion de fichier et se termine par "-sed.md"
Si plusieurs textes sont passés en paramètre en même temps, alors traite un texte à la fois.
N'utilise qu'un seul agent à la fois.