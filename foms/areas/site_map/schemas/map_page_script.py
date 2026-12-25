"""서버가 만들어 주는 지도 쪽에 넣는 길 찾기 스크립트 글."""

_MAP_ROUTE_JS = """
        <script>
        // 전역 변수
        window.selectedMarkers = [];
        window.currentRouteLine = null;
        window.routeStatus = null;
        window.mapObject = null;
        window.visualOverlapFrame = null;
        window.duplicateMarkerZoomThreshold = 14;
        
        // 지도 객체 참조 설정 (DOM 로드 후)
        document.addEventListener('DOMContentLoaded', function() {
            // Folium 지도 객체 찾기
            var mapKeys = Object.keys(window).filter(key => key.startsWith('map_'));
            if (mapKeys.length > 0) {
                window.mapObject = window[mapKeys[0]];
                if (window.mapObject) {
                    window.mapObject.whenReady(function() {
                        scheduleVisualOverlapRefresh();
                    });
                    window.mapObject.on('zoomend moveend resize', scheduleVisualOverlapRefresh);
                    setTimeout(scheduleVisualOverlapRefresh, 300);
                }
            }
        });

        function getRenderedMarkerPills() {
            return Array.from(document.querySelectorAll('.leaflet-marker-icon .foms-map-marker'));
        }

        function getMarkerPillByIndex(markerIndex) {
            var markerPills = getRenderedMarkerPills();
            return markerPills[markerIndex - 1] || null;
        }

        function clearMarkerVisualOffset(markerPill) {
            if (!markerPill) {
                return;
            }
            markerPill.style.transform = 'translate(0px, 0px)';
            markerPill.style.zIndex = '';
        }

        function setRenderedMarkerVisibility(markerPill, visible) {
            if (!markerPill) {
                return;
            }
            var wrapper = markerPill.closest('.leaflet-marker-icon');
            if (!wrapper) {
                return;
            }
            wrapper.style.display = visible ? '' : 'none';
            markerPill.style.pointerEvents = visible ? '' : 'none';
        }

        function getDuplicateMarkerLayoutMeta(markerPill) {
            if (!markerPill) {
                return null;
            }
            var groupKey = markerPill.dataset.duplicateGroupKey || '';
            var groupSize = parseInt(markerPill.dataset.duplicateGroupSize || '0', 10);
            var groupIndex = parseInt(markerPill.dataset.duplicateGroupIndex || '0', 10);
            if (!groupKey || groupSize <= 1 || groupIndex <= 0) {
                return null;
            }
            return {
                groupKey: groupKey,
                groupSize: groupSize,
                groupIndex: groupIndex,
            };
        }

        function buildDuplicateMarkerGroups(markerPills) {
            var duplicateGroups = {};
            markerPills.forEach(function(markerPill) {
                var meta = getDuplicateMarkerLayoutMeta(markerPill);
                if (!meta) {
                    return;
                }
                if (!duplicateGroups[meta.groupKey]) {
                    duplicateGroups[meta.groupKey] = [];
                }
                duplicateGroups[meta.groupKey].push({
                    pill: markerPill,
                    groupIndex: meta.groupIndex,
                });
            });
            return duplicateGroups;
        }

        function isDuplicateMarkerExpandedView() {
            if (!window.mapObject || typeof window.mapObject.getZoom !== 'function') {
                return true;
            }
            return window.mapObject.getZoom() >= window.duplicateMarkerZoomThreshold;
        }

        function applyDuplicateMarkerLayout() {
            var markerPills = getRenderedMarkerPills();
            if (!markerPills.length) {
                return;
            }

            markerPills.forEach(function(markerPill) {
                clearMarkerVisualOffset(markerPill);
                setRenderedMarkerVisibility(markerPill, true);
            });

            var duplicateGroups = buildDuplicateMarkerGroups(markerPills);
            var expandedView = isDuplicateMarkerExpandedView();

            Object.keys(duplicateGroups).forEach(function(groupKey) {
                var groupItems = duplicateGroups[groupKey];
                if (!groupItems || groupItems.length <= 1) {
                    return;
                }

                groupItems.sort(function(first, second) {
                    return first.groupIndex - second.groupIndex;
                });

                if (!expandedView) {
                    groupItems.forEach(function(groupItem, position) {
                        var routeState = groupItem.pill.dataset.routeState || 'none';
                        var forceVisible = routeState !== 'none';
                        var isRepresentative = position === 0;
                        setRenderedMarkerVisibility(groupItem.pill, isRepresentative || forceVisible);
                        clearMarkerVisualOffset(groupItem.pill);
                        if (isRepresentative || forceVisible) {
                            groupItem.pill.style.zIndex = String(300 + groupItems.length - position);
                        }
                    });
                    return;
                }

                var maxWidth = 0;
                var maxHeight = 0;
                groupItems.forEach(function(groupItem) {
                    var rect = groupItem.pill.getBoundingClientRect();
                    maxWidth = Math.max(maxWidth, rect.width || 0);
                    maxHeight = Math.max(maxHeight, rect.height || 0);
                });

                if (!maxWidth) {
                    maxWidth = 120;
                }
                if (!maxHeight) {
                    maxHeight = 36;
                }

                var columns = groupItems.length <= 4 ? groupItems.length : 3;
                var spacingX = Math.min(240, Math.max(88, Math.round(maxWidth * 1.1)));
                var spacingY = Math.max(52, Math.round(maxHeight * 1.35));

                groupItems.forEach(function(groupItem, position) {
                    var row = Math.floor(position / columns);
                    var rowStart = row * columns;
                    var rowCount = Math.min(columns, groupItems.length - rowStart);
                    var column = position % columns;
                    var rowCenter = (rowCount - 1) / 2;
                    var dx = Math.round((column - rowCenter) * spacingX);
                    var dy = -Math.round((row * spacingY) + (Math.abs(dx) * 0.16));

                    groupItem.pill.style.transform = 'translate(' + dx + 'px, ' + dy + 'px)';
                    groupItem.pill.style.zIndex = String(300 + position);
                });
            });
        }

        function applyMarkerTheme(markerPill, theme) {
            if (!markerPill || !theme) {
                return;
            }
            markerPill.style.background = theme.background;
            markerPill.style.border = (theme.borderWidth || '2px') + ' solid ' + theme.border;
            markerPill.style.color = theme.text;
            markerPill.style.boxShadow = '0 2px 8px ' + theme.shadow;
        }

        function getBaseMarkerTheme(markerPill) {
            return {
                background: markerPill.dataset.baseBackground || '#007bff',
                border: markerPill.dataset.baseBorder || '#ffffff',
                borderWidth: markerPill.dataset.baseBorderWidth || '2px',
                text: markerPill.dataset.baseText || '#ffffff',
                shadow: markerPill.dataset.baseShadow || 'rgba(0,0,0,0.25)',
            };
        }

        function getOverlapMarkerTheme(markerPill) {
            return {
                background: markerPill.dataset.overlapBackground || '#f8c8d8',
                border: markerPill.dataset.overlapBorder || '#e29ab7',
                borderWidth: markerPill.dataset.overlapBorderWidth || '2px',
                text: markerPill.dataset.overlapText || '#6c2845',
                shadow: markerPill.dataset.overlapShadow || 'rgba(232, 160, 186, 0.35)',
            };
        }

        function restoreMarkerTheme(markerPill) {
            if (!markerPill) {
                return;
            }
            if ((markerPill.dataset.routeState || 'none') !== 'none') {
                return;
            }
            if (markerPill.dataset.visualOverlap === 'true') {
                applyMarkerTheme(markerPill, getOverlapMarkerTheme(markerPill));
                return;
            }
            applyMarkerTheme(markerPill, getBaseMarkerTheme(markerPill));
        }

        function applyRouteMarkerTheme(markerPill, routeState) {
            if (!markerPill) {
                return;
            }
            markerPill.dataset.routeState = routeState || 'none';
            if (routeState === 'start') {
                applyMarkerTheme(markerPill, {
                    background: '#ff6b6b',
                    border: '#ff0000',
                    borderWidth: '3px',
                    text: '#ffffff',
                    shadow: 'rgba(0,0,0,0.25)',
                });
                return;
            }
            if (routeState === 'end') {
                applyMarkerTheme(markerPill, {
                    background: '#4caf50',
                    border: '#2e7d32',
                    borderWidth: '3px',
                    text: '#ffffff',
                    shadow: 'rgba(0,0,0,0.25)',
                });
                return;
            }
            restoreMarkerTheme(markerPill);
        }

        function rectanglesOverlap(firstRect, secondRect, padding) {
            var extra = padding || 0;
            return !(
                firstRect.right - extra <= secondRect.left + extra ||
                firstRect.left + extra >= secondRect.right - extra ||
                firstRect.bottom - extra <= secondRect.top + extra ||
                firstRect.top + extra >= secondRect.bottom - extra
            );
        }

        function hasDuplicateMarkerGroup(markerPill) {
            return !!getDuplicateMarkerLayoutMeta(markerPill);
        }

        function refreshVisualOverlapMarkers() {
            var markerPills = getRenderedMarkerPills();
            if (!markerPills.length) {
                return;
            }

            applyDuplicateMarkerLayout();

            markerPills.forEach(function(markerPill) {
                markerPill.dataset.visualOverlap = 'false';
                restoreMarkerTheme(markerPill);
            });

            var visibleMarkers = markerPills
                .map(function(markerPill) {
                    return {
                        pill: markerPill,
                        rect: markerPill.getBoundingClientRect(),
                    };
                })
                .filter(function(item) {
                    return item.rect.width > 0 && item.rect.height > 0;
                });

            var overlappingMarkers = new Set();
            for (var i = 0; i < visibleMarkers.length; i++) {
                for (var j = i + 1; j < visibleMarkers.length; j++) {
                    if (rectanglesOverlap(visibleMarkers[i].rect, visibleMarkers[j].rect, 6)) {
                        if (hasDuplicateMarkerGroup(visibleMarkers[i].pill)) {
                            overlappingMarkers.add(visibleMarkers[i].pill);
                        }
                        if (hasDuplicateMarkerGroup(visibleMarkers[j].pill)) {
                            overlappingMarkers.add(visibleMarkers[j].pill);
                        }
                    }
                }
            }

            overlappingMarkers.forEach(function(markerPill) {
                markerPill.dataset.visualOverlap = 'true';
                restoreMarkerTheme(markerPill);
            });
        }

        function scheduleVisualOverlapRefresh() {
            if (window.visualOverlapFrame) {
                window.cancelAnimationFrame(window.visualOverlapFrame);
            }
            window.visualOverlapFrame = window.requestAnimationFrame(function() {
                refreshVisualOverlapMarkers();
                window.visualOverlapFrame = null;
            });
        }

        function ensureRouteStatusPanel() {
            if (window.routeStatus) {
                return;
            }
            var statusDiv = document.createElement('div');
            statusDiv.style.cssText = 'position: fixed; top: 20px; right: 20px; background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); font-family: \"Malgun Gothic\", sans-serif; min-width: 250px; max-width: 400px; z-index: 1000;';
            statusDiv.innerHTML = '<h4 style=\"margin: 0 0 10px 0; color: #333;\">🚗 경로 계산</h4><p style=\"margin: 0; color: #666;\">주문 마커를 2개 선택하면 차량 이동 시간을 계산합니다.</p>';
            document.body.appendChild(statusDiv);
            window.routeStatus = statusDiv;
        }

        function escapeHtml(value) {
            return String(value == null ? '' : value)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        }

        function bindMarkerClickDelegation() {
            if (window.markerClickDelegationBound) {
                return;
            }
            document.addEventListener('click', function(event) {
                var markerPill = event.target.closest('.leaflet-marker-icon .foms-map-marker');
                if (!markerPill) {
                    return;
                }
                handleMarkerClick(
                    parseFloat(markerPill.dataset.lat || '0'),
                    parseFloat(markerPill.dataset.lng || '0'),
                    markerPill.dataset.orderId || '',
                    markerPill.dataset.customerName || '',
                    parseInt(markerPill.dataset.markerIndex || '0', 10)
                );
            });
            window.markerClickDelegationBound = true;
        }
        
        // 마커 클릭 핸들러
        function handleMarkerClick(lat, lng, orderId, customerName, markerIndex) {
            if (!window.selectedMarkers) {
                window.selectedMarkers = [];
            }
            if (!markerIndex) {
                return;
            }
            ensureRouteStatusPanel();
            
            if (window.selectedMarkers.length === 0) {
                // 첫 번째 마커 선택
                window.selectedMarkers.push({lat: lat, lng: lng, orderId: orderId, name: customerName, index: markerIndex});
                applyRouteMarkerTheme(getMarkerPillByIndex(markerIndex), 'start');
                window.routeStatus.innerHTML = '<div style="background: #e3f2fd; padding: 10px; border-radius: 5px; margin-bottom: 10px;"><strong>출발지 선택됨:</strong> ' + escapeHtml(customerName) + '<br><small>도착지를 선택해주세요.</small></div>';
                
            } else if (window.selectedMarkers.length === 1) {
                var start = window.selectedMarkers[0];
                
                if (String(start.orderId) === String(orderId)) {
                    alert('같은 주문을 선택했습니다. 다른 주문을 선택해주세요.');
                    return;
                }
                
                // 두 번째 마커 선택
                var end = {lat: lat, lng: lng, orderId: orderId, name: customerName, index: markerIndex};
                window.selectedMarkers.push(end);
                applyRouteMarkerTheme(getMarkerPillByIndex(markerIndex), 'end');
                // 경로 계산 시작
                calculateRoute(start, end);
                
            } else {
                // 초기화 후 다시 시작
                resetRouteCalculation();
                handleMarkerClick(lat, lng, orderId, customerName, markerIndex);
            }
        }
        
        // 경로 계산 함수
        function calculateRoute(start, end) {
            window.routeStatus.innerHTML = '<div style="background: #fff3cd; padding: 10px; border-radius: 5px;"><strong>경로 계산 중...</strong><br><small>잠시만 기다려주세요.</small></div>';
            
            fetch(`/api/calculate_route?start_lat=${encodeURIComponent(start.lat)}&start_lng=${encodeURIComponent(start.lng)}&end_lat=${encodeURIComponent(end.lat)}&end_lng=${encodeURIComponent(end.lng)}`)
                .then(response => {
                    if (!response.ok) {
                        throw new Error('HTTP ' + response.status);
                    }
                    return response.json();
                })
                .then(data => {
                    if (data.success) {
                        var routeData = data.data;
                        var startName = escapeHtml(start.name);
                        var endName = escapeHtml(end.name);
                        var distanceText = escapeHtml(routeData.summary.distance_text);
                        var durationText = escapeHtml(routeData.summary.duration_text);
                        var tollText = escapeHtml(routeData.summary.toll_text);
                        
                        // 경로 라인 그리기
                        if (window.currentRouteLine) {
                            window.mapObject.removeLayer(window.currentRouteLine);
                        }
                        
                        if (routeData.route_coords && routeData.route_coords.length > 0) {
                            window.currentRouteLine = L.polyline(routeData.route_coords, {
                                color: '#ff4757',
                                weight: 5,
                                opacity: 0.8
                            }).addTo(window.mapObject);
                            
                            // 경로에 맞게 지도 범위 조정
                            var bounds = L.latLngBounds([
                                [start.lat, start.lng],
                                [end.lat, end.lng]
                            ]);
                            window.mapObject.fitBounds(bounds, {padding: [50, 50]});
                        }
                        
                        // 결과 표시
                        var resultHtml = `
                            <div style="background: #d4edda; padding: 15px; border-radius: 5px; border-left: 4px solid #28a745;">
                                <h4 style="margin: 0 0 10px 0; color: #155724;">🚗 경로 정보</h4>
                                <div style="margin-bottom: 8px;"><strong>출발:</strong> ${startName}</div>
                                <div style="margin-bottom: 8px;"><strong>도착:</strong> ${endName}</div>
                                <div style="margin-bottom: 8px;"><strong>거리:</strong> ${distanceText}</div>
                                <div style="margin-bottom: 8px;"><strong>소요시간:</strong> ${durationText}</div>
                                <div style="margin-bottom: 15px;"><strong>통행료:</strong> ${tollText}</div>
                                <button onclick="resetRouteCalculation()" style="background: #6c757d; color: white; border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer; font-size: 12px;">초기화</button>
                            </div>
                        `;
                        window.routeStatus.innerHTML = resultHtml;
                        scheduleVisualOverlapRefresh();
                        
                    } else {
                        window.routeStatus.innerHTML = `<div style="background: #f8d7da; padding: 10px; border-radius: 5px; color: #721c24;"><strong>오류:</strong> ${escapeHtml(data.error)}</div>`;
                    }
                })
                .catch(error => {
                    console.error('경로 계산 오류:', error);
                    window.routeStatus.innerHTML = '<div style="background: #f8d7da; padding: 10px; border-radius: 5px; color: #721c24;"><strong>오류:</strong> 경로 계산에 실패했습니다.</div>';
                });
        }
        
        // 경로 계산 초기화
        function resetRouteCalculation() {
            if (window.selectedMarkers && window.selectedMarkers.length > 0) {
                window.selectedMarkers.forEach(function(selected) {
                    applyRouteMarkerTheme(getMarkerPillByIndex(selected.index), 'none');
                });
            }

            window.selectedMarkers = [];
            
            // 경로 라인 제거
            if (window.currentRouteLine && window.mapObject) {
                window.mapObject.removeLayer(window.currentRouteLine);
                window.currentRouteLine = null;
            }
            
            if (window.routeStatus) {
                window.routeStatus.innerHTML = '<h4 style="margin: 0 0 10px 0; color: #333;">🚗 경로 계산</h4><p style="margin: 0; color: #666;">주문 마커를 2개 선택하면 차량 이동 시간을 계산합니다.</p>';
            }
            scheduleVisualOverlapRefresh();
        }
        bindMarkerClickDelegation();
        </script>
        """
