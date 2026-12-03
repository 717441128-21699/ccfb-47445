<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <header class="topbar">
    <div class="topbar-inner">
      <RouterLink to="/order" class="brand">
        <span class="brand-seal">坝</span>
        <span>
          <span class="brand-title">坝坝宴 · 接单与出菜</span><br />
          <span class="brand-sub">川渝流动厨师班子 · 一灶一席</span>
        </span>
      </RouterLink>
      <nav class="nav">
        <RouterLink to="/order">主家点菜</RouterLink>
        <RouterLink to="/chef">厨师长备料</RouterLink>
        <RouterLink to="/serve">开席出菜</RouterLink>
        <RouterLink to="/progress">全场进度</RouterLink>
      </nav>
    </div>
  </header>
  <main class="shell" style="padding-top: 18px; padding-bottom: 48px">
    <RouterView />
  </main>
</template>
