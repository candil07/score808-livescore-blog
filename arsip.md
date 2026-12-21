---
layout: default
title: "Arsip Artikel Jadwal Bola"
description: "Arsip artikel jadwal bola harian, preview pertandingan, dan hasil sepak bola dari Score808 Livescore."
permalink: /arsip/
---

# Arsip Artikel

Semua artikel jadwal bola harian yang pernah diterbitkan, dari yang terbaru.

<ul class="post-list">
{% for post in site.posts %}
  <li>
    <h2><a href="{{ post.url | relative_url }}">{{ post.title }}</a></h2>
    <p class="post-meta">{{ post.date | date: "%d-%m-%Y" }}</p>
    {% if post.description %}<p class="post-excerpt">{{ post.description }}</p>{% endif %}
  </li>
{% endfor %}
</ul>
