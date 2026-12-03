      - name: Run sheaf analysis
        run: python sheaf_analysis.py

      - name: Build first 2-cell
        run: python scripts_first_2_cell

      - name: Consolidate research outputs
        run: python scripts/consolidate_outputs.py

      - name: Save consolidated result
        uses: actions/upload-artifact@v4
        with:
          name: stylometry-research-data
          path: dist/ALLILUYA_Complete_Research_Data.json