from gql import Client, gql
from gql.transport.aiohttp import AIOHTTPTransport
import requests
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

audioType = "sub"  # or dub

def SearchAnime(search_term=None):
  anilist_client = Client(
      transport=AIOHTTPTransport(url="https://graphql.anilist.co"),
  )

  AnilistQuery = gql('''
  query ($search: String!) {
    Page {
      media(search: $search, type: ANIME) {
        status
        episodes
        title {
          english
          romaji
        }
        id
        nextAiringEpisode {
          episode
        }
      }
    }
  }
  ''')

  print("Searching Anilist...")
  anilistResult = anilist_client.execute(
      AnilistQuery,
      variable_values={"search": search_term}
  )

  if anilistResult["Page"]["media"] == []:
    print("Anime not found on Anilist")
    exit(1)

  print(f"found {len(anilistResult['Page']['media'])} results, using first result")

  media = anilistResult["Page"]["media"][0]

  anime = (
  media["title"].get("english")
    or media["title"].get("romaji")
  )
  if anime == None:
    print("Anime found but has no title?")
    exit(1)

  print(f"Found anime: {anime}")

  anilistId = media["id"]

  match media["status"]:
      case "FINISHED": epCount = media["episodes"]
      case "RELEASING": epCount = media["nextAiringEpisode"]["episode"] - 1
      case "NOT_YET_RELEASED":
          print("Anime has not yet been released")
          exit(1)
      case "CANCELLED": 
          print("Anime has been cancelled")
          exit(1)

  return {"anime": anime, "anilistId": anilistId, "epCount": epCount}

def fetchAnimeId(animeName, anilistId):
  allanime_client = Client(
    transport=AIOHTTPTransport(url="https://api.allanime.day/api"),
  )

  AllanimeQuery = gql('''
query ExampleQuery($query: String!) {
  shows(search: {
    allowAdult: true
    allowUnknown: true
    query: $query
    }) {
    edges {
      aniListId
      _id
    }
  }
}
''')

  print("Searching Allanime...")
  allanimeResult = allanime_client.execute(
      AllanimeQuery,
      variable_values={"query": animeName}
  )

  edges = allanimeResult["shows"]["edges"]

  animeId = None
  for a in edges:
      if str(a["aniListId"]) == str(anilistId):
          animeId = a["_id"]
          break

  if animeId is None:
      print("Anime not found on Allanime")
      exit(1)

  return animeId

def fetchStreamLink(animeId, epNum, audioType):
  print("Fetching stream link from heavenscape...")

  url = requests.get(f'https://heavenscape.vercel.app/api/anime/search/{animeId}/{audioType}/{epNum}').json()['direct']

  if url is None:
      print("Stream link not found")
      exit(1)
  
  return url

def openInBrowser(anime, epNum, url):
  html = f'''
  <!doctype html>
  <html>

  <head>
      <title>{anime} - Episode {epNum}</title>
      <link rel="stylesheet" href="https://cdn.plyr.io/3.8.3/plyr.css" />
      <script src="https://cdn.plyr.io/3.8.3/plyr.polyfilled.js"></script>
  </head>

  <body>
      <video id="player" controls crossorigin>
          <source src="{url}" type="video/mp4" />
          Your browser does not support the video tag.
      </video>
  </body>
  <style>

  </style>
  <script>
      const player = new Plyr('#player', {{
          muted: false
      }});
  </script>

  </html>
  '''

  PORT = 8008

  class Handler(BaseHTTPRequestHandler):
      def do_GET(self):
          self.send_response(200)
          self.send_header('Content-type', 'text/html')
          self.end_headers()
          self.wfile.write(html.encode('utf-8'))

  httpd = HTTPServer(("", PORT), Handler)
  print(f"Serving at http://localhost:{PORT}")
  webbrowser.open(f"http://localhost:{PORT}")

  try:
      httpd.serve_forever()
  except KeyboardInterrupt:
      print("\nLeaving... Goodbye.")


if __name__ == "__main__":
  search_term = input("Enter anime name: ")
  searchResult = SearchAnime(search_term)

  anime = searchResult["anime"]
  anilistId = searchResult["anilistId"]
  epCount = searchResult["epCount"]

  animeId = fetchAnimeId(anime, anilistId)

  if epCount > 1:
    epNum = input(f"Enter episode number (1-{epCount}): ")
  else:
    epNum = "1"
  if not epNum.isdigit() or int(epNum) < 1 or int(epNum) > epCount:
      print("Invalid episode number")
      exit(1)
  epNum = int(epNum)

  streamLink = fetchStreamLink(animeId, epNum, audioType)

  print("press ctrl+c to exit")
  
  openInBrowser(anime, epNum, streamLink)