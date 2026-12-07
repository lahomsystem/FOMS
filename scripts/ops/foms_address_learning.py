from pathlib import Path
import sys

_repo_root = Path(__file__).resolve().parents[2]
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

import json
import os
import re
from difflib import SequenceMatcher
try:
    import Levenshtein
except ImportError:
    # Levenshtein이 없으면 기본 difflib 사용
    Levenshtein = None


class FOMSAddressLearningSystem:
    """FOMS 시스템용 주소 학습 시스템"""
    
    def __init__(self, learning_file="data/address/foms_address_learning_data.json"):
        self.learning_file = learning_file
        self.learning_data = self._load_learning_data()
        self._clean_patterns()  # 기존 데이터 정리
        self.patterns = self._extract_patterns()
    
    def _load_learning_data(self):
        """학습 데이터 로드"""
        if os.path.exists(self.learning_file):
            try:
                with open(self.learning_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"학습 데이터 로드 오류: {e}")
                return {"corrections": [], "patterns": {}}
        return {"corrections": [], "patterns": {}}
    
    def _clean_patterns(self):
        """기존 패턴 데이터 정리"""
        try:
            patterns = self.learning_data.get("patterns", {})
            cleaned_patterns = {}
            
            for word, replacements in patterns.items():
                if isinstance(replacements, list):
                    # 올바른 형식의 replacement만 유지
                    cleaned_replacements = []
                    for replacement in replacements:
                        if isinstance(replacement, dict) and "replacement" in replacement:
                            cleaned_replacements.append(replacement)
                        elif isinstance(replacement, str):
                            # 문자열인 경우 dict 형태로 변환
                            cleaned_replacements.append({
                                "replacement": replacement,
                                "confidence": 0.8,
                                "count": 1
                            })
                    
                    if cleaned_replacements:
                        cleaned_patterns[word] = cleaned_replacements
                elif isinstance(replacements, str):
                    # 문자열인 경우 리스트로 변환
                    cleaned_patterns[word] = [{
                        "replacement": replacements,
                        "confidence": 0.8,
                        "count": 1
                    }]
            
            self.learning_data["patterns"] = cleaned_patterns
            
        except Exception as e:
            print(f"패턴 정리 오류: {e}")
            # 오류 발생 시 패턴 초기화
            self.learning_data["patterns"] = {}
    
    def _calculate_similarity(self, addr1, addr2):
        """두 주소 간의 유사도 계산"""
        if Levenshtein:
            return 1 - (Levenshtein.distance(addr1, addr2) / max(len(addr1), len(addr2)))
        else:
            return SequenceMatcher(None, addr1, addr2).ratio()
    
    def _extract_patterns(self):
        """저장된 데이터에서 패턴 추출"""
        patterns = {}
        
        for correction in self.learning_data.get("corrections", []):
            original = correction["original"]
            corrected = correction["corrected"]
            
            # 도시/구 패턴 추출
            city_pattern = self._extract_city_pattern(original, corrected)
            if city_pattern:
                patterns.update(city_pattern)
        
        return patterns
    
    def _extract_city_pattern(self, original, corrected):
        """도시/구 패턴 추출"""
        patterns = {}
        
        # 시/도 패턴
        city_regex = r'(서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)'
        
        orig_cities = re.findall(city_regex, original)
        corr_cities = re.findall(city_regex, corrected)
        
        if orig_cities and corr_cities and orig_cities[0] != corr_cities[0]:
            patterns[orig_cities[0]] = corr_cities[0]
        
        return patterns
    
    def suggest_correction(self, address):
        """주소에 대한 수정 제안"""
        try:
            # 완전 일치 검색
            corrections = self.learning_data.get("corrections", [])
            for correction in corrections:
                if isinstance(correction, dict) and correction.get("original") == address:
                    return {
                        "suggested_address": correction.get("corrected", ""),
                        "latitude": correction.get("latitude"),
                        "longitude": correction.get("longitude"),
                        "confidence": 1.0,
                        "source": "exact_match"
                    }
            
            # 유사도 기반 검색
            best_match = None
            best_similarity = 0.0
            
            for correction in corrections:
                if isinstance(correction, dict) and "original" in correction:
                    try:
                        similarity = self._calculate_similarity(address, correction["original"])
                        if similarity > 0.8 and similarity > best_similarity:
                            best_similarity = similarity
                            best_match = correction
                    except Exception:
                        continue
            
            if best_match:
                return {
                    "suggested_address": best_match.get("corrected", ""),
                    "latitude": best_match.get("latitude"),
                    "longitude": best_match.get("longitude"),
                    "confidence": best_similarity,
                    "source": "similarity_match"
                }
            
            # 패턴 기반 수정
            try:
                corrected_address = self._apply_patterns(address)
                if corrected_address != address:
                    return {
                        "suggested_address": corrected_address,
                        "latitude": None,
                        "longitude": None,
                        "confidence": 0.7,
                        "source": "pattern_match"
                    }
            except Exception:
                pass
            
            return None
            
        except Exception as e:
            print(f"제안 생성 오류: {e}")
            return None
    
    def _apply_patterns(self, address):
        """저장된 패턴을 주소에 적용"""
        try:
            corrected = address
            
            # 도시/구 패턴 적용
            if hasattr(self, 'patterns') and isinstance(self.patterns, dict):
                for pattern, replacement in self.patterns.items():
                    if isinstance(pattern, str) and isinstance(replacement, str):
                        if pattern in corrected:
                            corrected = corrected.replace(pattern, replacement)
            
            # 저장된 패턴 적용
            patterns_data = self.learning_data.get("patterns", {})
            if isinstance(patterns_data, dict):
                for word, replacements in patterns_data.items():
                    if not isinstance(word, str) or word not in corrected:
                        continue
                    
                    if isinstance(replacements, list) and replacements:
                        try:
                            # 유효한 replacement만 필터링
                            valid_replacements = [
                                r for r in replacements 
                                if isinstance(r, dict) and "replacement" in r and "confidence" in r
                            ]
                            
                            if valid_replacements:
                                best_replacement = max(valid_replacements, key=lambda x: x.get("confidence", 0))
                                replacement_text = best_replacement.get("replacement", "")
                                if isinstance(replacement_text, str):
                                    corrected = corrected.replace(word, replacement_text)
                        except Exception:
                            continue
            
            return corrected
            
        except Exception as e:
            print(f"패턴 적용 오류: {e}")
            return address
