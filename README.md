# zadrya.github.io

The website of [Zadrya](https://github.com/Zadrya/Application), a harm reduction journal for iOS and Android: landing page, privacy policy and support, in English and Spanish.

The site is plain HTML and CSS without a build step: no analytics, no scripts, no cookies, and nothing loaded from another host. Its download button always gets the newest [release of the app](https://github.com/Zadrya/Application/releases).

## Development

```sh
make setup   # install the git hooks, once per clone
make serve   # show the site at http://localhost:8000
make check   # before every commit
make ci      # before opening a pull request
```

## License

GPL-3.0-or-later. See [LICENSE](LICENSE). The Inter font is under the [SIL Open Font License 1.1](LICENSES/OFL-1.1.txt).
