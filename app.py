import os
import tempfile
import re
import shutil
from flask import Flask, render_template, request, jsonify, send_file, after_this_request
import yt_dlp

app = Flask(__name__)

def format_duration(seconds):
    if not seconds:
        return "Unknown"
    mins, secs = divmod(int(seconds), 60)
    return f"{mins}:{secs:02d}"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/search', methods=['GET'])
def search_youtube():
    query = request.args.get('q', '').strip()
    if not query:
        return jsonify({'error': 'Search query is required'}), 400

    # Search for top 5 results without downloading
    ydl_opts = {
        'extract_flat': True,
        'skip_download': True,
        'quiet': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            search_results = ydl.extract_info(f"ytsearch5:{query}", download=False)
            
            items = []
            for entry in search_results.get('entries', []):
                # Fallback thumbnail URL if direct thumbnail not provided in flat extract
                video_id = entry.get('id')
                thumbnail = entry.get('thumbnail') or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
                
                items.append({
                    'id': video_id,
                    'title': entry.get('title', 'Unknown Title'),
                    'duration': format_duration(entry.get('duration')),
                    'thumbnail': thumbnail,
                    'channel': entry.get('uploader') or entry.get('channel', 'YouTube')
                })
                
            return jsonify({'results': items})
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/download', methods=['GET'])
def download_audio():
    video_id = request.args.get('id', '').strip()
    if not video_id:
        return "Missing video ID", 400

    url = f"https://www.youtube.com/watch?v={video_id}"
    temp_dir = tempfile.mkdtemp()

    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'outtmpl': os.path.join(temp_dir, '%(title)s.%(ext)s'),
        'quiet': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            raw_filename = ydl.prepare_filename(info)
            mp3_path = raw_filename.rsplit('.', 1)[0] + '.mp3'

        if not os.path.exists(mp3_path):
            # Fallback in case yt-dlp/ffmpeg named the output slightly differently
            mp3_files = [f for f in os.listdir(temp_dir) if f.lower().endswith('.mp3')]
            if not mp3_files:
                shutil.rmtree(temp_dir, ignore_errors=True)
                return "MP3 conversion failed: output file not found", 500
            mp3_path = os.path.join(temp_dir, mp3_files[0])

        raw_title = info.get('title') or 'audio'
        safe_title = re.sub(r'[\\/:*?"<>|]+', '_', raw_title).strip() or 'audio'
        clean_title = f"{safe_title}.mp3"

        @after_this_request
        def cleanup(response):
            shutil.rmtree(temp_dir, ignore_errors=True)
            return response

        return send_file(
            mp3_path,
            as_attachment=True,
            download_name=clean_title,
            mimetype='audio/mpeg',
        )

    except Exception as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        return f"Download failed: {str(e)}", 500



if __name__ == '__main__':
    app.run(debug=True, port=5000)