# -*- coding: utf-8 -*-
"""한국 산 이름 ↔ 로마자. 커먼즈 파일명·검색어가 로마자라 한글로 못 찾는다.

2026-12-14: 로마자 검색으로 치악산·속리산·무등산 등 185장을 받아 놓고도
한글 이름으로 매칭이 안 돼 '사진 있는 산 13곳'에 머물렀다."""

KO2EN = {
    '치악산': 'Chiaksan', '속리산': 'Songnisan', '계룡산': 'Gyeryongsan',
    '무등산': 'Mudeungsan', '월출산': 'Wolchulsan', '주왕산': 'Juwangsan',
    '가야산': 'Gayasan', '내장산': 'Naejangsan', '월악산': 'Woraksan',
    '도봉산': 'Dobongsan', '관악산': 'Gwanaksan', '청계산': 'Cheonggyesan',
    '수리산': 'Surisan', '운악산': 'Unaksan', '명지산': 'Myeongjisan',
    '화악산': 'Hwaaksan', '용문산': 'Yongmunsan', '유명산': 'Yumyeongsan',
    '천마산': 'Cheonmasan', '축령산': 'Chungnyeongsan', '소요산': 'Soyosan',
    '감악산': 'Gamaksan', '마니산': 'Manisan', '가리왕산': 'Gariwangsan',
    '두타산': 'Dutasan', '청옥산': 'Cheongoksan', '삼악산': 'Samaksan',
    '광덕산': 'Gwangdeoksan', '대성산': 'Daeseongsan', '연인산': 'Yeoninsan',
    '백운산': 'Baegunsan', '금오산': 'Geumosan', '금정산': 'Geumjeongsan',
    '신불산': 'Sinbulsan', '재약산': 'Jaeyaksan', '운문산': 'Unmunsan',
    '가지산': 'Gajisan', '팔공산': 'Palgongsan', '비슬산': 'Biseulsan',
    '토함산': 'Tohamsan', '청량산': 'Cheongnyangsan', '황매산': 'Hwangmaesan',
    '천성산': 'Cheonseongsan', '무학산': 'Muhaksan', '대둔산': 'Daedunsan',
    '마이산': 'Maisan', '모악산': 'Moaksan', '선운산': 'Seonunsan',
    '백암산': 'Baegamsan', '강천산': 'Gangcheonsan', '장안산': 'Jangansan',
    '민주지산': 'Minjujisan', '기백산': 'Gibaeksan', '황석산': 'Hwangseoksan',
    '천관산': 'Cheongwansan', '두륜산': 'Duryunsan', '조계산': 'Jogyesan',
    '팔영산': 'Paryeongsan', '미륵산': 'Mireuksan', '연화산': 'Yeonhwasan',
    '화왕산': 'Hwawangsan', '칠갑산': 'Chilgapsan', '천태산': 'Cheontaesan',
    '성인봉': 'Seonginbong', '남한산성': 'Namhansanseong', '문경새재': 'Mungyeongsaejae',
    '한계령': 'Hangyeryeong', '진부령': 'Jinburyeong',
    '설악산': 'Seoraksan', '지리산': 'Jirisan', '덕유산': 'Deogyusan',
    '소백산': 'Sobaeksan', '오대산': 'Odaesan', '태백산': 'Taebaeksan',
    '북한산': 'Bukhansan', '한라산': 'Hallasan',
}


def aliases(ko):
    """한글 산 이름 하나에 대해 찾아볼 낱말들."""
    en = KO2EN.get(ko)
    return [ko] + ([en, en.lower()] if en else [])
