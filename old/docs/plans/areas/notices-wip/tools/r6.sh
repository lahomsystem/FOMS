export D=/tmp/cmp TAG=r6
bash /tmp/be.sh notice_board 'drawing*,viewer*'
bash /tmp/be.sh alerts '*'
bash /tmp/be.sh alimtalk '*'
bash /tmp/ss.sh "alerts notice_board alimtalk" --without '.spinner-border'
